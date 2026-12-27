from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests.common import tagged

from .common import AccountingStudentTestCommon


@tagged('post_install', '-at_install')
class TestMf01ManualEntry(AccountingStudentTestCommon):
    """ACC-11 / ACC-AC-01. Dữ kiện theo EXAMPLES.md (tiền tệ 2 số lẻ)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_usd = cls.env['res.company'].create({
            'name': 'Group G Company USD',
            'currency_id': cls.env.ref('base.USD').id,
        })
        cls.cash, cls.revenue = (
            cls.env['account.account'].create({
                'name': name,
                'code': code,
                'account_type': account_type,
                'company_ids': [Command.set([cls.company_usd.id])],
            })
            for name, code, account_type in (
                ('DEMO-CASH', '111200', 'asset_cash'),
                ('DEMO-REVENUE', '511200', 'income'),
            )
        )
        cls.journal = cls.env['account.journal'].create({
            'name': 'General USD', 'code': 'GENU', 'type': 'general',
            'company_id': cls.company_usd.id,
        })
        cls.maker, cls.checker = (
            cls._create_test_user(
                name=login, login=login, company=cls.company_usd,
                groups=[cls.grp_base_user, cls.grp_staff],
            )
            for login in ('maker.mf01@test.local', 'checker.mf01@test.local')
        )

    def _draft(self, debit, credit):
        # check_move_validity=False: tạo được nháp lệch để thử validator của ACC-11
        return (
            self.env['account.move']
            .with_user(self.maker)
            .with_company(self.company_usd)
            .with_context(check_move_validity=False)
            .create({
                'move_type': 'entry',
                'date': fields.Date.context_today(self.env.user),
                'journal_id': self.journal.id,
                'company_id': self.company_usd.id,
                'line_ids': [
                    Command.create({'name': 'D', 'account_id': self.cash.id, 'debit': debit}),
                    Command.create({'name': 'C', 'account_id': self.revenue.id, 'credit': credit}),
                ],
            })
        )

    def _posted_balance(self, account):
        lines = self.env['account.move.line'].search([
            ('account_id', '=', account.id), ('parent_state', '=', 'posted'),
        ])
        return sum(lines.mapped('balance'))

    def test_01_balanced_entry_posts_only_once(self):
        move = self._draft(200.00, 200.00)
        move.action_submit_approval(expected_version=1)
        move.with_user(self.checker).action_approve_and_post(expected_version=2)
        with self.assertRaises(UserError):
            move.with_user(self.checker).action_approve_and_post(expected_version=2)
        self.assertEqual(move.state, 'posted')
        self.assertEqual(self._posted_balance(self.cash), 200.00)
        self.assertEqual(self._posted_balance(self.revenue), -200.00)

    def test_02_one_cent_difference_blocked(self):
        move = self._draft(200.00, 199.99)
        with self.assertRaises(UserError):
            move.action_submit_approval(expected_version=1)
        self.assertEqual(move.state, 'draft')
        self.assertEqual(move.approval_state, 'draft')
        self.assertEqual(move.version_no, 1)
        self.assertEqual(self._posted_balance(self.cash), 0.0)

    def test_03_archived_account_blocked(self):
        move = self._draft(200.00, 200.00)
        self.revenue.active = False
        with self.assertRaises(UserError):
            move.action_submit_approval()

    def test_04_period_locked_after_submit_keeps_move_pending(self):
        move = self._draft(200.00, 200.00)
        move.action_submit_approval()
        self.company_usd.fiscalyear_lock_date = move.date
        with self.assertRaises(UserError):
            move.with_user(self.checker).action_approve_and_post()
        self.assertEqual(move.state, 'draft')
        self.assertEqual(move.approval_state, 'pending')
