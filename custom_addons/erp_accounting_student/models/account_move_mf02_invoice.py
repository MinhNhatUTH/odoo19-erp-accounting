from odoo import _, api, models
from odoo.exceptions import UserError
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
        """ACC-12 / MF-02: Tạo hoặc lấy lại hóa đơn công nợ (AR/AP) theo cơ chế idempotent.

        Tận dụng ràng buộc DB `_unique_company_business_key_version` trên
        `(company_id, business_key, source_version)` từ `account_move_base.py`
        để đảm bảo gửi trùng sự kiện 2–3 lần vẫn chỉ tạo đúng 1 chứng từ.

        Trả về dict:
            {
                'move': account.move record,
                'created': bool (True nếu vừa tạo mới, False nếu lấy lại bản ghi cũ),
            }
        """
        self._check_feature_enabled()
        self._check_not_auditor_readonly()

        if not business_key or not str(business_key).strip():
            raise UserError(_("Thiếu business_key để xử lý hóa đơn công nợ chống trùng (idempotency)."))

        try:
            source_version_int = int(source_version)
        except (TypeError, ValueError) as exc:
            raise UserError(_("source_version không hợp lệ: %s", source_version)) from exc

        if source_version_int < 1:
            raise UserError(_("source_version phải lớn hơn hoặc bằng 1."))

        key = str(business_key).strip()
        target_company_id = company_id or vals.get('company_id') or self.env.company.id

        # 1. Tìm trước xem sự kiện (company_id, business_key, source_version) đã tồn tại chưa
        domain = [
            ('company_id', '=', target_company_id),
            ('business_key', '=', key),
            ('source_version', '=', source_version_int),
        ]
        existing = self.search(domain, limit=1)
        if existing:
            return {
                'move': existing,
                'created': False,
            }

        # 2. Chuẩn bị dữ liệu tạo mới, đảm bảo gắn đúng khóa chống trùng
        create_vals = dict(vals or {})
        create_vals.update({
            'company_id': target_company_id,
            'business_key': key,
            'source_version': source_version_int,
        })
        create_vals.setdefault('move_type', 'out_invoice')

        # 3. Dùng savepoint để nếu 2 request cùng chạy song song đụng UNIQUE constraint
        #    thì rollback riêng savepoint đó và trả về bản ghi đã được tạo trước.
        try:
            with self.env.cr.savepoint():
                move = self.create(create_vals)
                return {
                    'move': move,
                    'created': True,
                }
        except IntegrityError:
            existing = self.search(domain, limit=1)
            if existing:
                return {
                    'move': existing,
                    'created': False,
                }
            raise