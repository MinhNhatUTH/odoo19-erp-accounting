"""ACC-13 / MF03: controlled vendor payment and atomic bill allocation."""
from psycopg2 import errors

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

# An RPC caller cannot forge the identity of this Python-only token.
_WORKFLOW_TOKEN = object()
_PROTECTED = {
    'approval_state', 'version_no', 'bank_confirmation_state', 'submitted_by_id',
    'submitted_at', 'approved_by_id', 'approved_at', 'mf03_confirmed_by_id',
    'mf03_confirmed_at', 'mf03_allocated_amount',
}
_BUSINESS = {
    'amount', 'currency_id', 'company_id', 'journal_id', 'partner_id',
    'partner_type', 'payment_type', 'date', 'payment_method_line_id',
    'destination_account_id', 'partner_bank_id', 'payment_proof_key',
    'mf03_bill_id', 'mf03_is_advance', 'memo', 'payment_reference',
    'outstanding_account_id', 'invoice_ids', 'move_id',
}


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    approval_state = fields.Selection(
        selection=[
            ('draft', 'Nháp'),
            ('pending', 'Chờ duyệt'),
            ('approved', 'Đã duyệt'),
            ('rejected', 'Từ chối'),
        ],
        string='Trạng thái duyệt chi',
        default='draft',
        required=True,
        copy=False,
        index=True,
        readonly=True,
    )

    version_no = fields.Integer(
        string='Phiên bản',
        default=1,
        required=True,
        copy=False,
        readonly=True,
    )

    payment_proof_key = fields.Char(
        string='Mã bằng chứng chi',
        copy=False,
        index=True,
    )

    bank_confirmation_state = fields.Selection(
        selection=[
            ('pending', 'Chờ xác nhận ngân hàng'),
            ('confirmed', 'Đã xác nhận ngân hàng'),
        ],
        string='Xác nhận ngân hàng',
        default='pending',
        copy=False,
        required=True,
        readonly=True,
    )

    submitted_by_id = fields.Many2one(
        'res.users',
        string='Người gửi duyệt',
        readonly=True,
        copy=False,
    )

    submitted_at = fields.Datetime(
        string='Thời điểm gửi duyệt',
        readonly=True,
        copy=False,
    )

    approved_by_id = fields.Many2one(
        'res.users',
        string='Người duyệt',
        readonly=True,
        copy=False,
    )

    approved_at = fields.Datetime(
        string='Thời điểm duyệt',
        readonly=True,
        copy=False,
    )

    reject_reason = fields.Text(
        string='Lý do từ chối',
        copy=False,
    )


    mf03_bill_id = fields.Many2one(
        'account.move', string='Hóa đơn NCC cần phân bổ', copy=False,
        check_company=True, ondelete='restrict', index=True,
        domain="[('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), "
               "('company_id', '=', company_id)]",
    )
    mf03_approval_note = fields.Text(string='Ghi chú duyệt chi (ngoại lệ)', copy=False)
    mf03_is_advance = fields.Boolean(string='Khoản trả trước riêng', copy=False)
    mf03_allocated_amount = fields.Monetary(
        string='Đã phân bổ (MF03)', currency_field='currency_id',
        readonly=True, copy=False,
    )
    mf03_confirmed_by_id = fields.Many2one(
        'res.users', string='Người xác nhận ngân hàng', readonly=True, copy=False,
    )
    mf03_confirmed_at = fields.Datetime(
        string='Thời điểm xác nhận ngân hàng', readonly=True, copy=False,
    )
    mf03_open_amount = fields.Monetary(
        string='Dư nợ mở', currency_field='currency_id', compute='_compute_mf03_open_amount',
    )
    _mf03_unique_proof = models.Constraint(
        'UNIQUE(company_id, payment_proof_key)',
        'Mã bằng chứng chi đã được sử dụng trong công ty này.',
    )
    _mf03_positive_version = models.Constraint(
        'CHECK(version_no >= 1)', 'Phiên bản phải lớn hơn hoặc bằng 1.',
    )

    def _mf03_is_vendor(self):
        self.ensure_one()
        return self.partner_type == 'supplier' and self.payment_type == 'outbound'

    @api.depends('mf03_bill_id.amount_residual', 'mf03_bill_id.currency_id', 'currency_id')
    def _compute_mf03_open_amount(self):
        for payment in self:
            payment.mf03_open_amount = (
                payment.mf03_bill_id.amount_residual
                if payment.mf03_bill_id.currency_id == payment.currency_id else 0.0
            )

    @api.model
    def _mf03_proof_value(self, value):
        return (value or '').strip().upper() or False

    def _mf03_check_staff(self, *, chief=False):
        self.env['account.move']._check_feature_enabled()
        group = 'group_chief_accountant' if chief else 'group_accountant_staff'
        if not self.env.su and not self.env.user.has_group('erp_accounting_student.' + group):
            raise AccessError(_('Bạn không có quyền thực hiện thao tác MF03 này.'))
        self.check_access('write')
        if not self.env.su and any(p.company_id not in self.env.user.company_ids for p in self):
            raise AccessError(_('Phiếu thuộc công ty ngoài phạm vi được phép.'))

    def _mf03_internal(self):
        return self.with_context(_mf03_workflow_token=_WORKFLOW_TOKEN, expected_version=None)

    def _mf03_is_internal(self):
        return self.env.context.get('_mf03_workflow_token') is _WORKFLOW_TOKEN

    @api.model_create_multi
    def create(self, vals_list):
        clean = []
        for vals in vals_list:
            vals = dict(vals)
            if not self._mf03_is_internal() and _PROTECTED.intersection(vals):
                raise AccessError(_('Không được gán trực tiếp trường kiểm soát MF03.'))
            if 'payment_proof_key' in vals or 'default_payment_proof_key' in self.env.context:
                vals['payment_proof_key'] = self._mf03_proof_value(
                    vals.get('payment_proof_key', self.env.context.get('default_payment_proof_key'))
                )
            clean.append(vals)
        # Defaults (including context defaults) are also checked after creation.
        with self.env.cr.savepoint():
            records = super().create(clean)
            vendors = records.filtered(lambda p: p._mf03_is_vendor())
            for payment in vendors:
                if (payment.state != 'draft' or payment.move_id or
                        payment.approval_state != 'draft' or
                        payment.bank_confirmation_state != 'pending' or
                        payment.mf03_allocated_amount or payment.version_no < 1 or
                        payment.submitted_by_id or payment.approved_by_id or payment.mf03_confirmed_by_id):
                    raise UserError(_('Phiếu MF03 phải được tạo ở trạng thái nháp.'))
            return records

    def write(self, vals):
        vals = dict(vals)
        if self._mf03_is_internal():
            return super().write(vals)
        if _PROTECTED.intersection(vals):
            raise AccessError(_('Không được sửa trực tiếp trường kiểm soát MF03.'))
        if {'mf03_approval_note', 'reject_reason'}.intersection(vals):
            self.check_access('write')
            self._lock_and_check_version()
            if any(p._mf03_is_vendor() and p.approval_state not in ('draft', 'pending') for p in self):
                raise UserError(_('Không sửa ghi chú khi phiếu đã được duyệt hoặc từ chối.'))
        if 'payment_proof_key' in vals:
            vals['payment_proof_key'] = self._mf03_proof_value(vals['payment_proof_key'])
        if {'state'} & set(vals) or _BUSINESS.intersection(vals):
            # Serialize edits with approval/confirmation; no stale draft edit.
            self.check_access('write')
            self._lock_and_check_version()
            for payment in self:
                if payment._mf03_is_vendor():
                    if 'move_id' in vals and vals['move_id'] != payment.move_id.id:
                        raise UserError(_('Không được gắn bút toán trực tiếp vào phiếu MF03.'))
                    if 'state' in vals and vals['state'] != payment.state:
                        raise UserError(_('Dùng nút nghiệp vụ MF03 để đổi trạng thái phiếu.'))
                    if _BUSINESS.intersection(vals) and (
                        payment.approval_state != 'draft' or payment.state != 'draft'
                    ):
                        raise UserError(_('Không sửa nội dung phiếu đã gửi duyệt.'))
                elif {'payment_type', 'partner_type'}.intersection(vals):
                    if (vals.get('payment_type', payment.payment_type) == 'outbound'
                            and vals.get('partner_type', payment.partner_type) == 'supplier'
                            and (payment.state != 'draft' or vals.get('state', 'draft') != 'draft')):
                        raise UserError(_('Không chuyển phiếu đã xử lý thành phiếu MF03.'))
        vendors = self.filtered(lambda p: p._mf03_is_vendor())
        if vendors and _BUSINESS.intersection(vals):
            for payment in self:
                new_vals = dict(vals)
                if payment in vendors:
                    new_vals['version_no'] = payment.version_no + 1
                super(AccountPayment, payment).write(new_vals)
            return True
        return super().write(vals)

    def unlink(self):
        self.check_access('unlink')
        self._lock_and_check_version()
        if any(p._mf03_is_vendor() and p.approval_state != 'draft' for p in self):
            raise UserError(_('Không xóa phiếu MF03 đã gửi duyệt; cần xử lý điều chỉnh.'))
        return super().unlink()

    def _log_accounting_audit(self, *, action, prev_state, new_state, reason=''):
        for payment in self:
            self.env['erp.accounting.audit.log'].log_event(
                company=payment.company_id, res_model=payment._name, res_id=payment.id,
                record_ref=payment.name or f'account.payment#{payment.id}',
                action=action, prev_state=prev_state, new_state=new_state,
                version_no=payment.version_no, reason=reason,
            )

    def _lock_and_check_version(self, expected_version=None):
        if not self:
            return
        self.flush_recordset(['version_no'])
        self.env.cr.execute(
            "SELECT id, version_no FROM account_payment WHERE id IN %s ORDER BY id FOR UPDATE",
            [tuple(self.ids)],
        )
        versions = dict(self.env.cr.fetchall())
        self.invalidate_recordset()
        expected = expected_version if expected_version is not None else self.env.context.get('expected_version')
        if expected is not None:
            try:
                expected = int(expected)
            except (TypeError, ValueError) as exc:
                raise UserError(_('expected_version không hợp lệ.')) from exc
            if any(versions.get(p.id) != expected for p in self):
                raise UserError(_('Xung đột phiên bản phiếu. Vui lòng tải lại hồ sơ.'))

    def _mf03_open_lines(self, *, lock=False):
        self.ensure_one()
        bill = self.mf03_bill_id
        bill.check_access('read')
        if (bill.move_type != 'in_invoice' or bill.state != 'posted'
                or bill.company_id != self.company_id
                or bill.commercial_partner_id != self.partner_id.commercial_partner_id):
            raise UserError(_('Chọn hóa đơn NCC đã ghi sổ, đúng nhà cung cấp và công ty.'))
        if bill.currency_id != self.currency_id:
            raise UserError(_('Tiền tệ phiếu chi phải giống tiền tệ hóa đơn.'))
        lines = bill.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable')
        if not lines:
            raise UserError(_('Hóa đơn không có dòng công nợ phải trả.'))
        lines.check_access('read')
        if lock:
            # Distinct payment rows can target the SAME debt. Lock the shared
            # payable journal items, including installments, until commit.
            lines.flush_recordset(['amount_residual', 'amount_residual_currency'])
            try:
                with self.env.cr.savepoint(flush=False):
                    self.env.cr.execute(
                        "SELECT id FROM account_move_line WHERE id IN %s ORDER BY id FOR UPDATE NOWAIT",
                        [tuple(lines.ids)],
                    )
            except errors.LockNotAvailable as exc:
                raise UserError(_('Công nợ đang được phân bổ bởi giao dịch khác. Vui lòng thử lại.')) from exc
            lines.invalidate_recordset(['amount_residual', 'amount_residual_currency', 'reconciled'])
        return lines.filtered(lambda l: l.currency_id == self.currency_id
                              and self.currency_id.compare_amounts(l.amount_residual_currency, 0) < 0)

    def _mf03_validate(self, *, lock=False):
        self.ensure_one()
        if not self._mf03_is_vendor():
            raise UserError(_('MF03 chỉ áp dụng cho chi trả nhà cung cấp.'))
        if not self.partner_id or not self.currency_id or self.currency_id.compare_amounts(self.amount, 0) <= 0:
            raise UserError(_('Nhập nhà cung cấp và số tiền chi lớn hơn 0.'))
        if not self.payment_proof_key:
            raise UserError(_('Vui lòng nhập mã bằng chứng chi.'))
        if self.mf03_is_advance:
            if self.mf03_bill_id:
                raise UserError(_('Khoản trả trước phải là phiếu riêng, không gắn hóa đơn.'))
            return self.env['account.move.line']
        if not self.mf03_bill_id:
            raise UserError(_('Chọn hóa đơn hoặc đánh dấu khoản trả trước riêng.'))
        lines = self._mf03_open_lines(lock=lock)
        if lines and lines.account_id != self.destination_account_id:
            raise UserError(_('Tài khoản phải trả của phiếu phải khớp hóa đơn.'))
        open_amount = -sum(lines.mapped('amount_residual_currency'))
        if self.currency_id.compare_amounts(self.amount, open_amount) > 0:
            raise UserError(_('Số tiền vượt dư nợ mở (%s). Tách khoản trả trước thành phiếu riêng.', open_amount))
        return lines

    def _mf03_transition(self, vals, action, reason):
        self.ensure_one()
        prev = self.approval_state
        self._mf03_internal().write(dict(vals, version_no=self.version_no + 1))
        self._log_accounting_audit(
            action=action, prev_state=prev, new_state=self.approval_state, reason=reason,
        )

    def action_submit_approval(self, expected_version=None):
        self._mf03_check_staff()
        self._lock_and_check_version(expected_version)
        for payment in self:
            if payment.state != 'draft' or payment.approval_state != 'draft':
                raise UserError(_('Chỉ phiếu nháp mới được gửi duyệt.'))
            payment._mf03_validate()
            payment._mf03_transition({
                'approval_state': 'pending', 'submitted_by_id': self.env.uid,
                'submitted_at': fields.Datetime.now(),
            }, 'submit', 'Gửi đề nghị chi')
        return True

    def action_approve_payment(self, expected_version=None):
        self._mf03_check_staff()
        self._lock_and_check_version(expected_version)
        for payment in self:
            if payment.state != 'draft' or payment.approval_state != 'pending':
                raise UserError(_('Phiếu phải đang chờ duyệt.'))
            payment._mf03_validate()
            threshold = self.env['account.move']._get_approval_threshold()
            amount = payment.currency_id._convert(
                payment.amount, payment.company_id.currency_id, payment.company_id, payment.date,
            )
            chief = self.env.su or self.env['account.move']._is_chief_accountant()
            high = payment.company_id.currency_id.compare_amounts(amount, threshold) >= 0
            self_approval = self.env.user in (payment.submitted_by_id | payment.create_uid)
            if chief and high and self_approval and not (payment.mf03_approval_note or '').strip():
                raise UserError(_('Kế toán trưởng tự duyệt phiếu đạt/vượt hạn mức phải ghi chú lý do.'))
            if not chief:
                if (self.env['account.move']._is_maker_checker_enforced()
                        and self_approval):
                    raise AccessError(_('Không được tự duyệt phiếu do mình lập/gửi.'))
                if high:
                    raise AccessError(_('Đạt/vượt hạn mức: chỉ Kế toán trưởng được duyệt.'))
            payment._mf03_transition({
                'approval_state': 'approved', 'approved_by_id': self.env.uid,
                'approved_at': fields.Datetime.now(),
            }, 'approve_post', 'Duyệt đề nghị chi; chưa ghi sổ/chưa phân bổ. ' + (payment.mf03_approval_note or ''))
        return True

    def action_reject_payment(self, reason=None, expected_version=None):
        self._mf03_check_staff(chief=True)
        self._lock_and_check_version(expected_version)
        for payment in self:
            if payment.approval_state != 'pending':
                raise UserError(_('Chỉ phiếu đang chờ duyệt mới được từ chối.'))
            final_reason = (reason or payment.reject_reason or '').strip()
            if not final_reason:
                raise UserError(_('Nhập lý do từ chối.'))
            payment._mf03_transition({
                'approval_state': 'rejected', 'reject_reason': final_reason,
            }, 'reject', final_reason)
        return True

    def action_confirm_bank(self, expected_version=None):
        """Manually verify external bank evidence, then post + reconcile atomically."""
        self.ensure_one()
        self._mf03_check_staff(chief=True)
        with self.env.cr.savepoint():
            self._lock_and_check_version(expected_version)
            if self.bank_confirmation_state == 'confirmed':
                return True  # retry of same payment cannot allocate again
            if self.approval_state != 'approved' or self.state != 'draft':
                raise UserError(_('Phiếu phải được duyệt và chưa ghi sổ.'))
            # Recheck after acquiring the shared debt lock, not just at submit.
            lines = self._mf03_validate(lock=True)
            if not self.outstanding_account_id:
                raise UserError(_('Cần cấu hình tài khoản chi trung gian cho phương thức thanh toán.'))
            internal = self._mf03_internal()
            internal.write({
                'bank_confirmation_state': 'confirmed',
                'mf03_confirmed_by_id': self.env.uid,
                'mf03_confirmed_at': fields.Datetime.now(),
            })
            # Use Odoo core post, not hand-written debit/credit journal entries.
            super(AccountPayment, internal).action_post()
            if self.move_id.state != 'posted':
                raise UserError(_('Odoo chưa tạo bút toán thanh toán đã ghi sổ.'))
            if lines:
                counterpart = self.move_id.line_ids.filtered(
                    lambda l: l.account_id == self.destination_account_id
                    and self.currency_id.compare_amounts(l.amount_residual_currency, 0) > 0
                )
                if (len(counterpart) != 1 or counterpart.currency_id != self.currency_id
                        or self.currency_id.compare_amounts(counterpart.amount_residual_currency, self.amount)):
                    raise UserError(_('Dòng phải trả của phiếu không khớp số tiền đề nghị.'))
                (lines | counterpart).with_context(_mf03_workflow_token=_WORKFLOW_TOKEN).reconcile()
                counterpart.invalidate_recordset(['amount_residual_currency', 'reconciled'])
                if not self.currency_id.is_zero(counterpart.amount_residual_currency):
                    raise UserError(_('Phiếu chi chưa được phân bổ hết. Giao dịch đã rollback.'))
            internal.write({
                'mf03_allocated_amount': self.amount if lines else 0.0,
                'version_no': self.version_no + 1,
            })
            self._log_accounting_audit(
                action='other', prev_state='approved/pending_bank', new_state='confirmed',
                reason='Xác nhận bằng chứng ngân hàng và phân bổ: ' + self.payment_proof_key,
            )
        return True

    def action_post(self):
        if any(p._mf03_is_vendor() for p in self):
            raise UserError(_('Chi NCC: gửi duyệt, duyệt rồi xác nhận ngân hàng qua MF03.'))
        return super().action_post()

    def action_validate(self):
        if any(p._mf03_is_vendor() for p in self):
            raise UserError(_('Chi NCC phải xác nhận qua MF03.'))
        return super().action_validate()
