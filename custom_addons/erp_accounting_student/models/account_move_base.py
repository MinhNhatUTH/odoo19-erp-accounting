from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

PROTECTED_WORKFLOW_FIELDS = {
    'approval_state',
    'version_no',
    'submitted_by_id',
    'submitted_at',
    'approved_by_id',
    'approved_at',
}

PROTECTED_POSTED_FIELDS = {
    'line_ids',
    'invoice_line_ids',
    'date',
    'invoice_date',
    'journal_id',
    'partner_id',
    'currency_id',
    'company_id',
    'move_type',
}

BUSINESS_VERSIONED_FIELDS = {
    'date',
    'invoice_date',
    'ref',
    'narration',
    'partner_id',
    'journal_id',
    'currency_id',
    'line_ids',
    'invoice_line_ids',
    'business_key',
    'source_version',
    'reject_reason',
    'origin_move_id',
}


class AccountMove(models.Model):
    _inherit = 'account.move'

    approval_state = fields.Selection(
        selection=[
            ('draft', 'Draft (Nháp)'),
            ('pending', 'Pending Approval (Chờ duyệt)'),
            ('approved', 'Approved (Đã duyệt)'),
            ('rejected', 'Rejected (Từ chối)'),
        ],
        string='Approval Status',
        default='draft',
        required=True,
        copy=False,
        index=True,
        readonly=True,
    )
    version_no = fields.Integer(
        string='Document Version',
        default=1,
        required=True,
        copy=False,
        readonly=True,
        help='Optimistic concurrency version incremented on business edits and approval transitions.',
    )
    business_key = fields.Char(
        string='Business Event Key',
        copy=False,
        index=True,
        help='External/inter-module business key for idempotent accounting processing.',
    )
    source_version = fields.Integer(
        string='Source Version',
        default=1,
        copy=False,
        help='Version of the upstream source document paired with business_key.',
    )
    submitted_by_id = fields.Many2one(
        'res.users',
        string='Submitted By',
        copy=False,
        readonly=True,
    )
    submitted_at = fields.Datetime(
        string='Submitted At',
        copy=False,
        readonly=True,
    )
    approved_by_id = fields.Many2one(
        'res.users',
        string='Approved By',
        copy=False,
        readonly=True,
    )
    approved_at = fields.Datetime(
        string='Approved At',
        copy=False,
        readonly=True,
    )
    reject_reason = fields.Text(
        string='Rejection Reason',
        copy=False,
    )
    origin_move_id = fields.Many2one(
        'account.move',
        string='Original Adjusted Entry',
        copy=False,
        index=True,
        help='Links an adjustment or reversal entry back to the original posted entry.',
    )

    _unique_company_business_key_version = models.Constraint(
        'UNIQUE(company_id, business_key, source_version)',
        'Một chứng từ nguồn và phiên bản (company_id, business_key, source_version) chỉ được hạch toán một lần!',
    )
    _positive_version_no = models.Constraint(
        'CHECK(version_no >= 1)',
        'Phiên bản hồ sơ (version_no) bắt buộc lớn hơn hoặc bằng 1.',
    )

    # -------------------------------------------------------------------------
    # Role, Feature Toggle & Policy Helpers (ACC-10 Base Contract)
    # -------------------------------------------------------------------------

    @api.model
    def _check_feature_enabled(self):
        enabled = (
            self.env['ir.config_parameter']
            .sudo()
            .get_param('erp_accounting_student.feature_enabled', 'True')
        )
        if str(enabled).strip().lower() in ('false', '0', 'no', 'off'):
            raise UserError(
                _("Chức năng mở rộng Kế toán (erp_accounting_student) đang tạm ngưng theo cấu hình hệ thống.")
            )

    @api.model
    def _is_chief_accountant(self, user=None):
        user = user or self.env.user
        return user.has_group('erp_accounting_student.group_chief_accountant')

    @api.model
    def _is_accountant_staff(self, user=None):
        user = user or self.env.user
        return user.has_group('erp_accounting_student.group_accountant_staff')

    @api.model
    def _is_auditor_only(self, user=None):
        user = user or self.env.user
        return (
            user.has_group('erp_accounting_student.group_auditor')
            and not user.has_group('erp_accounting_student.group_accountant_staff')
        )

    @api.model
    def _check_not_auditor_readonly(self):
        if not self.env.su and self._is_auditor_only():
            raise AccessError(
                _("Kiểm soát viên chỉ có quyền đọc sổ và nhật ký, không được phép tạo, sửa, xóa hoặc chuyển trạng thái bút toán.")
            )

    def _check_move_company_access(self):
        if self.env.su:
            return
        allowed_companies = self.env.user.company_ids
        for move in self:
            if move.company_id and move.company_id not in allowed_companies:
                raise AccessError(
                    _("Bạn không có quyền thao tác trên chứng từ thuộc đơn vị %(company)s.", company=move.company_id.display_name)
                )

    @api.model
    def _get_approval_threshold(self):
        raw_val = (
            self.env['ir.config_parameter']
            .sudo()
            .get_param('erp_accounting_student.approval_threshold', '10000000.0')
        )
        try:
            return float(raw_val)
        except (TypeError, ValueError):
            return 10000000.0

    @api.model
    def _is_maker_checker_enforced(self):
        raw_val = (
            self.env['ir.config_parameter']
            .sudo()
            .get_param('erp_accounting_student.enforce_maker_checker', 'True')
        )
        return str(raw_val).strip().lower() not in ('false', '0', 'no', 'off')

    def _get_move_company_amount(self):
        self.ensure_one()
        debit_total = sum(self.line_ids.mapped('debit'))
        credit_total = sum(self.line_ids.mapped('credit'))
        signed_total = abs(self.amount_total_signed or 0.0)
        return max(debit_total, credit_total, signed_total)

    def _check_can_approve_move(self):
        self.ensure_one()
        self._check_not_auditor_readonly()
        if self.env.su:
            return
        if not self._is_accountant_staff():
            raise AccessError(
                _("Bạn không có quyền Kế toán để duyệt hoặc ghi sổ chứng từ.")
            )
        if self._is_chief_accountant():
            return

        # Rules for Accountant Staff (non-Chief):
        preparer = self.submitted_by_id or self.create_uid
        if self._is_maker_checker_enforced() and preparer == self.env.user:
            raise AccessError(
                _("Nguyên tắc tách người lập – người duyệt (G0): Kế toán viên không được tự duyệt chứng từ do chính mình lập hoặc gửi duyệt.")
            )
        threshold = self._get_approval_threshold()
        amount = self._get_move_company_amount()
        if amount >= threshold:
            raise AccessError(
                _(
                    "Giá trị chứng từ (%(amount).2f) đạt hoặc vượt hạn mức duyệt (%(threshold).2f). Chỉ Kế toán trưởng mới được duyệt và ghi sổ.",
                    amount=amount,
                    threshold=threshold,
                )
            )

    # -------------------------------------------------------------------------
    # Optimistic Concurrency & Row Locking (version_no / expected_version)
    # -------------------------------------------------------------------------

    def _lock_and_check_version(self, expected_version=None):
        if not self:
            return
        self.env.cr.execute(
            "SELECT id, version_no FROM account_move WHERE id IN %s FOR UPDATE",
            [tuple(self.ids)],
        )
        db_versions = dict(self.env.cr.fetchall())
        self.invalidate_recordset(['version_no', 'state', 'approval_state'])

        exp_ver = (
            expected_version
            if expected_version is not None
            else self.env.context.get('expected_version')
        )
        if exp_ver is not None:
            try:
                exp_ver_int = int(exp_ver)
            except (TypeError, ValueError) as exc:
                raise UserError(_("Giá trị expected_version không hợp lệ: %s", exp_ver)) from exc

            for move in self:
                cur_ver = db_versions.get(move.id, move.version_no)
                if cur_ver != exp_ver_int:
                    raise UserError(
                        _(
                            "Xung đột phiên bản (Version Conflict) trên chứng từ %(name)s: phiên bản yêu cầu v%(exp)s nhưng bản hiện tại trên máy chủ là v%(cur)s. Vui lòng tải lại hồ sơ.",
                            name=move.display_name,
                            exp=exp_ver_int,
                            cur=cur_ver,
                        )
                    )

    def _log_accounting_audit(self, *, action, prev_state, new_state, reason=''):
        AuditLog = self.env['erp.accounting.audit.log']
        for move in self:
            AuditLog.log_event(
                company=move.company_id,
                res_model=move._name,
                res_id=move.id,
                record_ref=move.name or move.ref or f'account.move#{move.id}',
                action=action,
                prev_state=prev_state,
                new_state=new_state,
                version_no=move.version_no,
                reason=reason,
            )

    # -------------------------------------------------------------------------
    # Extension Hooks for Team Members (ACC-11, ACC-12, ACC-MF-05)
    # -------------------------------------------------------------------------

    def _hook_validate_before_submit(self):
        """Extension point for ACC-11 (balance tolerance 0.00 & active accounts) and period checks."""
        for move in self:
            if not move.line_ids:
                raise UserError(_("Chứng từ phải có ít nhất một dòng định khoản trước khi gửi duyệt."))

    def _hook_validate_before_post(self):
        """Extension point for ACC-11 (RQ-CORE-01) and Sprint 2 ACC-MF-05 (period lock inside transaction)."""
        for move in self:
            if not move.line_ids:
                raise UserError(_("Chứng từ phải có dòng định khoản hợp lệ trước khi ghi sổ."))

    # -------------------------------------------------------------------------
    # Approval Workflow Actions
    # -------------------------------------------------------------------------

    def action_submit_approval(self, expected_version=None):
        self._check_feature_enabled()
        self._check_not_auditor_readonly()
        self._check_move_company_access()
        if not self.env.su and not self._is_accountant_staff():
            raise AccessError(_("Chỉ Kế toán viên hoặc Kế toán trưởng mới được phép gửi duyệt chứng từ."))

        self._lock_and_check_version(expected_version=expected_version)
        now = fields.Datetime.now()
        for move in self:
            if move.state != 'draft' or move.approval_state not in ('draft', 'rejected'):
                raise UserError(
                    _("Chỉ chứng từ Nháp hoặc Từ chối mới có thể gửi duyệt (trạng thái hiện tại: %(state)s / %(app)s).", state=move.state, app=move.approval_state)
                )
            move._hook_validate_before_submit()
            prev_approval = move.approval_state
            next_version = move.version_no + 1
            move.with_context(_internal_workflow_write=True, _skip_auto_version_bump=True).write(
                {
                    'approval_state': 'pending',
                    'submitted_by_id': self.env.user.id,
                    'submitted_at': now,
                    'reject_reason': False,
                    'version_no': next_version,
                }
            )
            move._log_accounting_audit(
                action='submit',
                prev_state=prev_approval,
                new_state='pending',
            )
        return True

    def action_approve_and_post(self, expected_version=None):
        self._check_feature_enabled()
        self._check_not_auditor_readonly()
        self._check_move_company_access()
        self._lock_and_check_version(expected_version=expected_version)

        now = fields.Datetime.now()
        for move in self:
            if move.state == 'posted' or move.approval_state == 'approved':
                raise UserError(
                    _("Chứng từ %(name)s đã được duyệt/ghi sổ trước đó (chống duyệt ghi sổ hai lần).", name=move.display_name)
                )
            if move.state != 'draft' or move.approval_state != 'pending':
                raise UserError(
                    _("Chứng từ %(name)s phải ở trạng thái Chờ duyệt (pending) trước khi duyệt và ghi sổ.", name=move.display_name)
                )
            move._check_can_approve_move()
            move._hook_validate_before_post()

            prev_approval = move.approval_state
            next_version = move.version_no + 1
            move.with_context(_internal_workflow_write=True, _skip_auto_version_bump=True).write(
                {
                    'approval_state': 'approved',
                    'approved_by_id': self.env.user.id,
                    'approved_at': now,
                    'version_no': next_version,
                }
            )
            move.with_context(_approved_post_flow=True, _skip_auto_version_bump=True).action_post()
            move._log_accounting_audit(
                action='approve_post',
                prev_state=prev_approval,
                new_state='posted',
            )
        return True

    def action_reject_approval(self, reason=None, expected_version=None):
        self._check_feature_enabled()
        self._check_not_auditor_readonly()
        self._check_move_company_access()
        if not self.env.su and not self._is_chief_accountant():
            raise AccessError(_("Chỉ Kế toán trưởng mới có quyền từ chối duyệt chứng từ."))

        self._lock_and_check_version(expected_version=expected_version)
        ctx_reason = reason if reason is not None else self.env.context.get('reject_reason')

        for move in self:
            if move.state != 'draft' or move.approval_state != 'pending':
                raise UserError(
                    _("Chỉ có thể từ chối các chứng từ đang ở trạng thái Chờ duyệt (pending).")
                )
            final_reason = (ctx_reason if ctx_reason is not None else (move.reject_reason or '')).strip()
            if not final_reason:
                raise UserError(_("Bắt buộc nhập lý do từ chối duyệt chứng từ (reject_reason)."))

            next_version = move.version_no + 1
            move.with_context(_internal_workflow_write=True, _skip_auto_version_bump=True).write(
                {
                    'approval_state': 'rejected',
                    'reject_reason': final_reason,
                    'version_no': next_version,
                }
            )
            move._log_accounting_audit(
                action='reject',
                prev_state='pending',
                new_state='rejected',
                reason=final_reason,
            )
        return True

    # -------------------------------------------------------------------------
    # Core ORM & Native Action Overrides (Server-side Enforcement)
    # -------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        self._check_not_auditor_readonly()
        if not self.env.su and not self.env.context.get('_internal_workflow_write'):
            for vals in vals_list:
                forbidden = PROTECTED_WORKFLOW_FIELDS & set(vals)
                if forbidden:
                    raise AccessError(
                        _("Không được gán trực tiếp các trường trạng thái kiểm soát khi tạo mới: %s", ', '.join(sorted(forbidden)))
                    )
        records = super(AccountMove, self.with_context(_creating_move=True)).create(vals_list)
        records._check_move_company_access()
        return records

    def write(self, vals):
        self._check_not_auditor_readonly()
        self._check_move_company_access()

        if not self.env.su and not self.env.context.get('_internal_workflow_write'):
            forbidden = PROTECTED_WORKFLOW_FIELDS & set(vals)
            if forbidden:
                raise AccessError(
                    _("Không được ghi đè trực tiếp các trường kiểm soát duyệt/phiên bản: %s", ', '.join(sorted(forbidden)))
                )

        if PROTECTED_POSTED_FIELDS & set(vals):
            if any(move.state == 'posted' for move in self):
                raise UserError(
                    _("Không được sửa trực tiếp bút toán đã ghi sổ. Vui lòng lập bút toán đảo hoặc điều chỉnh có liên kết chứng từ gốc.")
                )

        is_internal = (
            self.env.context.get('_creating_move')
            or self.env.context.get('_skip_auto_version_bump')
            or self.env.context.get('_internal_workflow_write')
        )

        if not is_internal and 'expected_version' in self.env.context:
            self._lock_and_check_version()

        should_bump_version = (
            not is_internal
            and bool(BUSINESS_VERSIONED_FIELDS & set(vals))
            and 'version_no' not in vals
        )

        if should_bump_version and len(self) > 1:
            res = True
            for move in self:
                move_vals = dict(vals, version_no=move.version_no + 1)
                res = super(AccountMove, move).write(move_vals) and res
            return res

        if should_bump_version and len(self) == 1:
            vals = dict(vals, version_no=self.version_no + 1)

        return super().write(vals)

    def unlink(self):
        self._check_not_auditor_readonly()
        self._check_move_company_access()
        for move in self:
            if move.state == 'posted' or move.approval_state == 'approved':
                raise UserError(
                    _("Không được phép xóa bút toán đã được duyệt hoặc đã ghi sổ.")
                )
            if (
                not self.env.su
                and not self._is_chief_accountant()
                and move.approval_state == 'pending'
                and move.submitted_by_id != self.env.user
            ):
                raise AccessError(
                    _("Kế toán viên không được xóa chứng từ đang chờ duyệt của người khác.")
                )
        return super().unlink()

    def button_draft(self):
        self._check_not_auditor_readonly()
        self._check_move_company_access()
        if any(move.state == 'posted' for move in self):
            raise UserError(
                _("Theo chính sách kế toán (G0), không được đưa bút toán đã ghi sổ về Nháp để sửa trực tiếp. Vui lòng tạo bút toán đảo/điều chỉnh.")
            )
        return super().button_draft()

    def action_post(self):
        self._check_not_auditor_readonly()
        self._check_move_company_access()

        if self.env.context.get('_approved_post_flow'):
            return super().action_post()

        if 'expected_version' in self.env.context:
            self._lock_and_check_version()

        for move in self:
            if move.state == 'posted':
                raise UserError(
                    _("Chứng từ %(name)s đã được ghi sổ trước đó.", name=move.display_name)
                )
            if not self.env.su and not self._is_chief_accountant():
                if move.approval_state != 'pending':
                    raise UserError(
                        _("Kế toán viên phải gửi duyệt chứng từ (Chờ duyệt) trước khi thực hiện duyệt và ghi sổ.")
                    )
                move._check_can_approve_move()
            move._hook_validate_before_post()

        prev_states = {move.id: move.approval_state for move in self}
        res = super(AccountMove, self.with_context(_skip_auto_version_bump=True)).action_post()

        now = fields.Datetime.now()
        for move in self:
            next_version = move.version_no + 1
            move.with_context(_internal_workflow_write=True, _skip_auto_version_bump=True).write(
                {
                    'approval_state': 'approved',
                    'approved_by_id': self.env.user.id,
                    'approved_at': now,
                    'version_no': next_version,
                }
            )
            move._log_accounting_audit(
                action='approve_post',
                prev_state=prev_states.get(move.id, 'draft'),
                new_state='posted',
            )
        return res
