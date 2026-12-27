from odoo import _, api, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    @api.model_create_multi
    def create(self, vals_list):
        # Trả recordset về context của người gọi: cờ nội bộ _creating_move của
        # ACC-10 không được giữ lại, nếu không lần sửa sau sẽ không tăng version_no.
        records = super().create(vals_list)
        return self.browse(records.ids)

    def _lock_and_check_version(self, expected_version=None):
        # Ghi các thay đổi đang chờ (version_no, state) xuống DB trước khi
        # ACC-10 đọc lại bằng SQL ... FOR UPDATE trong cùng transaction.
        self.flush_recordset()
        return super()._lock_and_check_version(expected_version=expected_version)

    def _hook_validate_before_submit(self):
        super()._hook_validate_before_submit()
        self._validate_manual_entry_balance_and_period()

    def _hook_validate_before_post(self):
        super()._hook_validate_before_post()
        self._validate_manual_entry_balance_and_period()

    def _validate_manual_entry_balance_and_period(self):
        """ACC-11 / ACC-RQ-CORE-01: chỉ áp dụng cho bút toán thủ công."""
        for move in self.filtered(lambda m: m.move_type == 'entry'):
            lines = move.line_ids.filtered(
                lambda l: l.display_type not in ('line_section', 'line_subsection', 'line_note')
            )
            if len(lines) < 2:
                raise UserError(_("Bút toán phải có ít nhất 2 dòng Nợ/Có."))

            currency = move.company_id.currency_id
            debit = sum(lines.mapped('debit'))
            credit = sum(lines.mapped('credit'))
            if not currency.is_zero(debit - credit):
                raise UserError(_(
                    "Bút toán không cân đối: Nợ %(debit)s, Có %(credit)s.",
                    debit=debit, credit=credit,
                ))
            if currency.is_zero(debit):
                raise UserError(_("Tổng Nợ/Có phải lớn hơn 0."))

            archived = lines.account_id.filtered(lambda a: not a.active)
            if archived:
                raise UserError(_(
                    "Tài khoản đã ngừng sử dụng: %s",
                    ', '.join(archived.mapped('display_name')),
                ))

            if move.company_id._get_violated_lock_dates(
                move.date, bool(lines.tax_ids), move.journal_id
            ):
                raise UserError(_("Ngày hạch toán %s thuộc kỳ đã khóa.", move.date))
