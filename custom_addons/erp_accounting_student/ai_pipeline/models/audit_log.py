from odoo import _, api, fields, models
from odoo.exceptions import AccessError


class ErpAccountingAuditLog(models.Model):
    _name = 'erp.accounting.audit.log'
    _description = 'ERP Accounting Immutable Audit Log'
    _order = 'id desc'
    _rec_name = 'record_ref'

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        index=True,
        readonly=True,
    )
    res_model = fields.Char(
        string='Resource Model',
        required=True,
        index=True,
        readonly=True,
    )
    res_id = fields.Integer(
        string='Resource ID',
        required=True,
        index=True,
        readonly=True,
    )
    record_ref = fields.Char(
        string='Document Reference',
        required=True,
        readonly=True,
    )
    action = fields.Selection(
        selection=[
            ('submit', 'Submit for Approval'),
            ('approve_post', 'Approve & Post'),
            ('reject', 'Reject Approval'),
            ('period_lock', 'Lock Period'),
            ('period_reopen', 'Reopen Period'),
            ('ai_accept', 'Accept AI Proposal'),
            ('ai_reject', 'Reject AI Proposal'),
            ('other', 'Other Sensitive Action'),
        ],
        string='Action',
        required=True,
        index=True,
        readonly=True,
    )
    actor_id = fields.Many2one(
        'res.users',
        string='Performed By',
        required=True,
        index=True,
        readonly=True,
    )
    prev_state = fields.Char(string='Previous State', readonly=True)
    new_state = fields.Char(string='New State', readonly=True)
    version_no = fields.Integer(string='Document Version', readonly=True)
    reason = fields.Text(string='Reason / Note', readonly=True)
    logged_at = fields.Datetime(
        string='Timestamp',
        default=fields.Datetime.now,
        required=True,
        readonly=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get('_allow_audit_log_create'):
            raise AccessError(
                _("Nhật ký kiểm toán chỉ được sinh tự động từ các thao tác nghiệp vụ hợp lệ tại máy chủ.")
            )
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(
            _("Nhật ký kiểm toán (Audit Log) là bất biến, không được phép chỉnh sửa.")
        )

    def unlink(self):
        raise AccessError(
            _("Nhật ký kiểm toán (Audit Log) là bất biến, không được phép xóa.")
        )

    @api.model
    def log_event(
        self,
        *,
        company,
        res_model,
        res_id,
        record_ref,
        action,
        prev_state='',
        new_state='',
        version_no=1,
        reason='',
    ):
        """Record an immutable audit entry after caller permissions are verified."""
        actor = self.env.user
        if not self.env.su and company not in actor.company_ids:
            raise AccessError(
                _("Người dùng không có quyền thao tác trên đơn vị %(company)s.", company=company.display_name)
            )
        return (
            self.sudo()
            .with_context(_allow_audit_log_create=True)
            .create(
                {
                    'company_id': company.id,
                    'res_model': res_model,
                    'res_id': res_id,
                    'record_ref': record_ref or f'{res_model},{res_id}',
                    'action': action,
                    'actor_id': actor.id,
                    'prev_state': prev_state or '',
                    'new_state': new_state or '',
                    'version_no': version_no,
                    'reason': reason or '',
                    'logged_at': fields.Datetime.now(),
                }
            )
        )
