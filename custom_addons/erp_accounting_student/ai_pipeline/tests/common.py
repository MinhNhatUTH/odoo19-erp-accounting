from odoo import Command, fields
from odoo.tests.common import TransactionCase


class AccountingStudentTestCommon(TransactionCase):
    """Shared Odoo 19.0 test base for Group G (ACC-10..ACC-13).

    Provides two isolated companies, ordinary users for each role (no superuser bypass),
    and minimal Odoo 19.0 chart of accounts + general journal fixtures.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.currency_vnd = cls.env.ref('base.VND', raise_if_not_found=False)
        if not cls.currency_vnd:
            cls.currency_vnd = cls.env['res.currency'].create(
                {
                    'name': 'VND_TEST',
                    'symbol': '₫',
                    'rounding': 1.0,
                }
            )
        elif not cls.currency_vnd.active:
            cls.currency_vnd.active = True

        cls.company_a = cls.env['res.company'].create(
            {
                'name': 'Group G Company A',
                'currency_id': cls.currency_vnd.id,
            }
        )
        cls.company_b = cls.env['res.company'].create(
            {
                'name': 'Group G Company B',
                'currency_id': cls.currency_vnd.id,
            }
        )

        # Configure deterministic G0 parameters
        icp = cls.env['ir.config_parameter'].sudo()
        icp.set_param('erp_accounting_student.feature_enabled', 'True')
        icp.set_param('erp_accounting_student.approval_threshold', '10000000.0')
        icp.set_param('erp_accounting_student.enforce_maker_checker', 'True')

        # Odoo 19.0 accounts use company_ids (Many2many)
        cls.account_cash_a = cls.env['account.account'].create(
            {
                'name': 'Cash VND Company A',
                'code': '111100',
                'account_type': 'asset_cash',
                'company_ids': [Command.set([cls.company_a.id])],
            }
        )
        cls.account_revenue_a = cls.env['account.account'].create(
            {
                'name': 'Revenue Company A',
                'code': '511100',
                'account_type': 'income',
                'company_ids': [Command.set([cls.company_a.id])],
            }
        )
        cls.journal_general_a = cls.env['account.journal'].create(
            {
                'name': 'General Operations A',
                'code': 'GENA',
                'type': 'general',
                'company_id': cls.company_a.id,
            }
        )

        # Security group references
        cls.grp_base_user = cls.env.ref('base.group_user')
        cls.grp_auditor = cls.env.ref('erp_accounting_student.group_auditor')
        cls.grp_staff = cls.env.ref('erp_accounting_student.group_accountant_staff')
        cls.grp_chief = cls.env.ref('erp_accounting_student.group_chief_accountant')

        # Ordinary users (using Odoo 19.0 group_ids on res.users)
        cls.user_outside = cls._create_test_user(
            name='Outside User',
            login='outside.acc10@test.local',
            company=cls.company_a,
            groups=[cls.grp_base_user],
        )
        cls.user_auditor = cls._create_test_user(
            name='Auditor User A',
            login='auditor.acc10@test.local',
            company=cls.company_a,
            groups=[cls.grp_base_user, cls.grp_auditor],
        )
        cls.user_staff_a = cls._create_test_user(
            name='Accountant Staff A1',
            login='staff1.acc10@test.local',
            company=cls.company_a,
            groups=[cls.grp_base_user, cls.grp_staff],
        )
        cls.user_staff_b = cls._create_test_user(
            name='Accountant Staff A2',
            login='staff2.acc10@test.local',
            company=cls.company_a,
            groups=[cls.grp_base_user, cls.grp_staff],
        )
        cls.user_chief_a = cls._create_test_user(
            name='Chief Accountant A',
            login='chief.a.acc10@test.local',
            company=cls.company_a,
            groups=[cls.grp_base_user, cls.grp_chief],
        )
        cls.user_chief_b = cls._create_test_user(
            name='Chief Accountant B',
            login='chief.b.acc10@test.local',
            company=cls.company_b,
            groups=[cls.grp_base_user, cls.grp_chief],
        )

    @classmethod
    def _create_test_user(cls, *, name, login, company, groups):
        return (
            cls.env['res.users']
            .with_context(no_reset_password=True)
            .create(
                {
                    'name': name,
                    'login': login,
                    'email': login,
                    'company_id': company.id,
                    'company_ids': [Command.set([company.id])],
                    'group_ids': [Command.set([g.id for g in groups])],
                }
            )
        )

    def _create_balanced_draft_move(
        self,
        *,
        user,
        amount=500000.0,
        ref='TEST-ENTRY',
        business_key=False,
        source_version=1,
    ):
        vals = {
            'move_type': 'entry',
            'date': fields.Date.context_today(self.env.user),
            'journal_id': self.journal_general_a.id,
            'company_id': self.company_a.id,
            'ref': ref,
            'line_ids': [
                Command.create(
                    {
                        'name': 'Debit Cash',
                        'account_id': self.account_cash_a.id,
                        'debit': amount,
                        'credit': 0.0,
                    }
                ),
                Command.create(
                    {
                        'name': 'Credit Revenue',
                        'account_id': self.account_revenue_a.id,
                        'debit': 0.0,
                        'credit': amount,
                    }
                ),
            ],
        }
        if business_key:
            vals['business_key'] = business_key
            vals['source_version'] = source_version
        return (
            self.env['account.move']
            .with_user(user)
            .with_company(self.company_a)
            .create(vals)
        )
