from odoo import _, api, models
from odoo.exceptions import AccessError, UserError
from psycopg2 import IntegrityError


class AccountMove(models.Model):
    _inherit = 'account.move'

    @api.model
    def create_or_get_invoice_receivable_payable(
        self,
        vals,
        business_key,
        source_version=1,
        company_id=None,
    ):
        """ACC-12 / MF-02: Create or get an idempotent AR/AP invoice.

        Returns:
            {
                'move': account.move record,
                'created': bool,
            }
        """

        # ---------------------------------------------------------
        # 1. Feature toggle and access control
        # ---------------------------------------------------------
        self._check_feature_enabled()
        self._check_not_auditor_readonly()

        if not self.env.su and not self._is_accountant_staff():
            raise AccessError(
                _("Chỉ Kế toán viên hoặc Kế toán trưởng mới được tạo hóa đơn công nợ.")
            )

        # ---------------------------------------------------------
        # 2. Validate business_key
        # ---------------------------------------------------------
        if not business_key or not str(business_key).strip():
            raise UserError(
                _("Thiếu business_key để xử lý hóa đơn công nợ chống trùng.")
            )

        key = str(business_key).strip()

        # ---------------------------------------------------------
        # 3. Validate source_version
        # ---------------------------------------------------------
        try:
            source_version_int = int(source_version)
        except (TypeError, ValueError) as exc:
            raise UserError(
                _("source_version không hợp lệ: %s", source_version)
            ) from exc

        if source_version_int < 1:
            raise UserError(
                _("source_version phải lớn hơn hoặc bằng 1.")
            )

        # ---------------------------------------------------------
        # 4. Determine target company
        # ---------------------------------------------------------
        create_vals = dict(vals or {})

        target_company_id = (
            company_id
            or create_vals.get('company_id')
            or self.env.company.id
        )

        try:
            target_company_id = int(target_company_id)
        except (TypeError, ValueError) as exc:
            raise UserError(_("company_id không hợp lệ.")) from exc

        company = self.env['res.company'].browse(
            target_company_id
        ).exists()

        if not company:
            raise UserError(_("Công ty không tồn tại."))

        if (
            not self.env.su
            and company not in self.env.user.company_ids
        ):
            raise AccessError(
                _("Bạn không có quyền thao tác trên công ty này.")
            )

        Move = self.with_company(company)

        # ---------------------------------------------------------
        # 5. Validate invoice type
        # ---------------------------------------------------------
        move_type = create_vals.get('move_type', 'out_invoice')

        allowed_types = {
            'out_invoice',
            'in_invoice',
            'out_refund',
            'in_refund',
        }

        if move_type not in allowed_types:
            raise UserError(
                _("Loại hóa đơn không hợp lệ: %s", move_type)
            )

        create_vals.update({
            'company_id': company.id,
            'move_type': move_type,
            'business_key': key,
            'source_version': source_version_int,
        })

        # ---------------------------------------------------------
        # 6. Idempotency check before creation
        # ---------------------------------------------------------
        domain = [
            ('company_id', '=', company.id),
            ('business_key', '=', key),
            ('source_version', '=', source_version_int),
        ]

        existing = Move.search(domain, limit=1)

        if existing:
            return {
                'move': existing,
                'created': False,
            }

        # ---------------------------------------------------------
        # 7. Create invoice inside savepoint
        # ---------------------------------------------------------
        try:
            with Move.env.cr.savepoint():
                move = Move.create(create_vals)

                # -------------------------------------------------
                # 8. Validate partner
                # -------------------------------------------------
                if not move.partner_id:
                    raise UserError(
                        _("Hóa đơn phải có đối tác (partner_id).")
                    )

                partner = move.partner_id.commercial_partner_id

                # -------------------------------------------------
                # 9. Validate invoice lines
                # -------------------------------------------------
                invoice_lines = move.invoice_line_ids.filtered(
                    lambda line: line.display_type == 'product'
                )

                if not invoice_lines:
                    raise UserError(
                        _("Hóa đơn phải có ít nhất một dòng sản phẩm hợp lệ.")
                    )

                # -------------------------------------------------
                # 10. Validate partner receivable/payable account
                # -------------------------------------------------
                if move_type in ('out_invoice', 'out_refund'):
                    partner_account = partner.property_account_receivable_id
                else:
                    partner_account = partner.property_account_payable_id

                if not partner_account:
                    raise UserError(
                        _("Đối tác chưa được cấu hình tài khoản công nợ.")
                    )

                if not partner_account.active:
                    raise UserError(
                        _("Tài khoản công nợ của đối tác đã bị vô hiệu hóa.")
                    )

                if (
                    partner_account.company_id
                    and partner_account.company_id != company
                ):
                    raise UserError(
                        _("Tài khoản công nợ không thuộc công ty của hóa đơn.")
                    )

                # -------------------------------------------------
                # 11. Validate account of every invoice line
                # -------------------------------------------------
                for line in invoice_lines:
                    account = line.account_id

                    if not account:
                        raise UserError(
                            _("Dòng hóa đơn phải có tài khoản kế toán.")
                        )

                    if not account.active:
                        raise UserError(
                            _("Tài khoản %s đã bị vô hiệu hóa.")
                            % account.display_name
                        )

                    if (
                        account.company_id
                        and account.company_id != company
                    ):
                        raise UserError(
                            _("Tài khoản %s không thuộc công ty của hóa đơn.")
                            % account.display_name
                        )

                # -------------------------------------------------
                # 12. Flush inside savepoint
                # -------------------------------------------------
                move.flush_recordset()

                return {
                    'move': move,
                    'created': True,
                }

        except IntegrityError:
            # Another request may have created the same invoice.
            existing = Move.search(domain, limit=1)

            if existing:
                return {
                    'move': existing,
                    'created': False,
                }

            # Re-raise unrelated database integrity errors.
            raise