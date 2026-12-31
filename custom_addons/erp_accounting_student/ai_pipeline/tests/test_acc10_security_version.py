from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError
from odoo.tests.common import tagged
from odoo.tools import mute_logger

from .common import AccountingStudentTestCommon


@tagged('post_install', '-at_install')
class TestAcc10SecurityAndVersionLock(AccountingStudentTestCommon):

    def test_01_effective_group_hierarchy(self):
        """Verify 3-tier role inheritance and native Odoo 19.0 accounting group mapping."""
        self.assertTrue(self.user_auditor.has_group('erp_accounting_student.group_student'))
        self.assertTrue(self.user_auditor.has_group('account.group_account_readonly'))
        self.assertFalse(self.user_auditor.has_group('erp_accounting_student.group_accountant_staff'))

        self.assertTrue(self.user_staff_a.has_group('erp_accounting_student.group_student'))
        self.assertTrue(self.user_staff_a.has_group('erp_accounting_student.group_auditor'))
        self.assertTrue(self.user_staff_a.has_group('account.group_account_user'))
        self.assertFalse(self.user_staff_a.has_group('erp_accounting_student.group_chief_accountant'))

        self.assertTrue(self.user_chief_a.has_group('erp_accounting_student.group_accountant_staff'))
        self.assertTrue(self.user_chief_a.has_group('account.group_account_manager'))

    def test_02_outside_user_and_auditor_readonly_enforcement(self):
        """Outside user is blocked; Auditor can only read entries & audit logs, never mutate."""
        move = self._create_balanced_draft_move(user=self.user_staff_a, amount=300000.0)
        move.with_user(self.user_staff_a).action_submit_approval(expected_version=1)

        # Outside user has no access to account.move or audit logs
        with self.assertRaises(AccessError):
            self.env['account.move'].with_user(self.user_outside).browse(move.id).read(['ref'])
        with self.assertRaises(AccessError):
            self.env['erp.accounting.audit.log'].with_user(self.user_outside).search([])

        # Auditor CAN read move and audit log in Company A
        auditor_move = move.with_user(self.user_auditor)
        self.assertEqual(auditor_move.approval_state, 'pending')
        logs = self.env['erp.accounting.audit.log'].with_user(self.user_auditor).search(
            [('res_model', '=', 'account.move'), ('res_id', '=', move.id)]
        )
        self.assertEqual(len(logs), 1)

        # Auditor CANNOT create, write, unlink, submit, or post via direct RPC/ORM
        with self.assertRaises(AccessError):
            self._create_balanced_draft_move(user=self.user_auditor, amount=100000.0)
        with self.assertRaises(AccessError):
            auditor_move.write({'ref': 'TAMPERED'})
        with self.assertRaises(AccessError):
            auditor_move.action_approve_and_post()
        with self.assertRaises(AccessError):
            auditor_move.unlink()

    def test_03_maker_checker_and_threshold_policy(self):
        """Staff cannot bypass approval, self-approve, or approve >= 10,000,000 VND threshold."""
        # 1. Below-threshold entry (500,000 VND)
        low_move = self._create_balanced_draft_move(user=self.user_staff_a, amount=500000.0)
        self.assertEqual(low_move.version_no, 1)

        # Cannot bypass via direct action_post() or direct write on approval_state
        with self.assertRaises(UserError):
            low_move.with_user(self.user_staff_a).action_post()
        with self.assertRaises(AccessError):
            low_move.with_user(self.user_staff_a).write({'approval_state': 'approved'})

        # Submit -> v2 pending
        low_move.with_user(self.user_staff_a).action_submit_approval(expected_version=1)
        self.assertEqual(low_move.version_no, 2)
        self.assertEqual(low_move.approval_state, 'pending')

        # Maker (Staff A1) CANNOT self-approve own entry
        with self.assertRaises(AccessError):
            low_move.with_user(self.user_staff_a).action_approve_and_post(expected_version=2)

        # Peer Staff (Staff A2) CAN approve entry below threshold
        low_move.with_user(self.user_staff_b).action_approve_and_post(expected_version=2)
        self.assertEqual(low_move.state, 'posted')
        self.assertEqual(low_move.approval_state, 'approved')
        self.assertEqual(low_move.version_no, 3)

        # 2. High-value entry (>= 10,000,000 VND) -> only Chief Accountant can approve
        high_move = self._create_balanced_draft_move(user=self.user_staff_a, amount=15000000.0)
        high_move.with_user(self.user_staff_a).action_submit_approval(expected_version=1)

        with self.assertRaises(AccessError):
            high_move.with_user(self.user_staff_b).action_approve_and_post(expected_version=2)

        high_move.with_user(self.user_chief_a).action_approve_and_post(expected_version=2)
        self.assertEqual(high_move.state, 'posted')
        self.assertEqual(high_move.approved_by_id, self.user_chief_a)

    def test_04_optimistic_version_lock_and_double_post_prevention(self):
        """Stale expected_version and second approve/post calls are deterministically rejected."""
        move = self._create_balanced_draft_move(user=self.user_staff_a, amount=400000.0)
        self.assertEqual(move.version_no, 1)

        # Editing business field bumps version_no to 2
        move.with_user(self.user_staff_a).write({'ref': 'UPDATED-REF-V2'})
        self.assertEqual(move.version_no, 2)

        # Submitting with stale expected_version=1 fails
        with self.assertRaises(UserError):
            move.with_user(self.user_staff_a).action_submit_approval(expected_version=1)

        # Submitting with current expected_version=2 succeeds -> v3
        move.with_user(self.user_staff_a).action_submit_approval(expected_version=2)
        self.assertEqual(move.version_no, 3)

        # Chief approving with stale expected_version=2 fails
        with self.assertRaises(UserError):
            move.with_user(self.user_chief_a).action_approve_and_post(expected_version=2)

        # Chief approving with expected_version=3 succeeds -> v4
        move.with_user(self.user_chief_a).action_approve_and_post(expected_version=3)
        self.assertEqual(move.version_no, 4)

        # Second approval attempt on already posted entry is rejected
        with self.assertRaises(UserError):
            move.with_user(self.user_chief_a).action_approve_and_post()

    def test_05_reject_reason_posted_immutability_and_audit_immutability(self):
        """Rejection requires reason; posted entries and audit logs cannot be mutated or deleted."""
        move = self._create_balanced_draft_move(user=self.user_staff_a, amount=800000.0)
        move.with_user(self.user_staff_a).action_submit_approval(expected_version=1)

        # Staff cannot reject; Chief cannot reject without reason
        with self.assertRaises(AccessError):
            move.with_user(self.user_staff_b).action_reject_approval(reason='Wrong account')
        with self.assertRaises(UserError):
            move.with_user(self.user_chief_a).action_reject_approval(reason='   ')

        # Chief rejects with mandatory reason -> v3 rejected
        move.with_user(self.user_chief_a).action_reject_approval(
            reason='Missing supporting voucher number',
            expected_version=2,
        )
        self.assertEqual(move.approval_state, 'rejected')
        self.assertEqual(move.version_no, 3)

        # Staff fixes ref (-> v4), resubmits (-> v5), Chief approves (-> v6 posted)
        move.with_user(self.user_staff_a).write({'ref': 'VOUCHER-2026-009'})
        move.with_user(self.user_staff_a).action_submit_approval(expected_version=4)
        move.with_user(self.user_chief_a).action_approve_and_post(expected_version=5)
        self.assertEqual(move.state, 'posted')
        self.assertEqual(move.version_no, 6)

        # Posted entry cannot be edited, reset to draft, or deleted
        with self.assertRaises(UserError):
            move.with_user(self.user_chief_a).write({'partner_id': self.company_a.partner_id.id})
        with self.assertRaises(UserError):
            move.with_user(self.user_chief_a).button_draft()
        with self.assertRaises(UserError):
            move.with_user(self.user_chief_a).unlink()

        # Audit logs recorded all 4 transitions and are completely immutable
        logs = self.env['erp.accounting.audit.log'].with_user(self.user_auditor).search(
            [('res_model', '=', 'account.move'), ('res_id', '=', move.id)]
        )
        self.assertEqual(len(logs), 4)
        with self.assertRaises(AccessError):
            logs[0].with_user(self.user_chief_a).write({'reason': 'Tamper'})
        with self.assertRaises(AccessError):
            logs[0].with_user(self.user_chief_a).unlink()
        with self.assertRaises(AccessError):
            self.env['erp.accounting.audit.log'].with_user(self.user_chief_a).create(
                {
                    'company_id': self.company_a.id,
                    'res_model': 'account.move',
                    'res_id': move.id,
                    'record_ref': 'FORGED',
                    'action': 'approve_post',
                    'actor_id': self.user_chief_a.id,
                }
            )

    def test_06_multi_company_isolation_feature_toggle_and_business_key(self):
        """Cross-company Chief Accountant is blocked; feature toggle & unique business_key work."""
        move = self._create_balanced_draft_move(
            user=self.user_staff_a,
            amount=250000.0,
            business_key='INV-EVENT-001',
            source_version=1,
        )
        move.with_user(self.user_staff_a).action_submit_approval(expected_version=1)

        # Chief Accountant of Company B cannot read or approve Company A's entry or audit log
        with self.assertRaises(AccessError):
            move.with_user(self.user_chief_b).with_company(self.company_b).read(['ref'])
        comp_b_logs = (
            self.env['erp.accounting.audit.log']
            .with_user(self.user_chief_b)
            .with_company(self.company_b)
            .search([('res_id', '=', move.id)])
        )
        self.assertFalse(comp_b_logs)

        # Duplicate (company_id, business_key, source_version) hits DB unique constraint
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            self._create_balanced_draft_move(
                user=self.user_staff_a,
                amount=250000.0,
                business_key='INV-EVENT-001',
                source_version=1,
            )

        # Feature toggle disables custom actions cleanly without uninstalling module
        self.env['ir.config_parameter'].sudo().set_param(
            'erp_accounting_student.feature_enabled', 'False'
        )
        try:
            with self.assertRaises(UserError):
                move.with_user(self.user_chief_a).action_approve_and_post(expected_version=2)
        finally:
            self.env['ir.config_parameter'].sudo().set_param(
                'erp_accounting_student.feature_enabled', 'True'
            )
