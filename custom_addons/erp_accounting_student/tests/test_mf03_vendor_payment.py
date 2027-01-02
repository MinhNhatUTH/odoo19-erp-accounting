"""ACC-AC-03: ordinary-user functional tests for MF03."""
from psycopg2 import IntegrityError, errors
from unittest.mock import patch
from unittest import TestCase
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import tagged

from .common import AccountingStudentTestCommon


def make_vendor_fixture(env, company, prefix='MF03'):
    """Test fixture reusable from the independent-session Odoo shell race test."""
    account = env['account.account'].with_company(company)

    def make_account(name, code, kind, reconcile=False):
        return account.create({
            'name': name, 'code': code, 'account_type': kind,
            'company_ids': [Command.set(company.ids)], 'reconcile': reconcile,
        })

    payable = make_account(prefix + ' Payable', '331303', 'liability_payable', True)
    expense = make_account(prefix + ' Expense', '641303', 'expense')
    clearing = make_account(prefix + ' Outstanding payments', '113303', 'asset_current', True)
    bank = make_account(prefix + ' Bank', '112303', 'asset_cash')
    Journal = env['account.journal'].with_company(company)
    purchase = Journal.create({
        'name': prefix + ' Purchase', 'code': 'MF03P', 'type': 'purchase',
        'company_id': company.id,
    })
    journal = Journal.create({
        'name': prefix + ' Bank', 'code': 'MF03B', 'type': 'bank',
        'company_id': company.id, 'default_account_id': bank.id,
    })
    method = journal.outbound_payment_method_line_ids.filtered(lambda l: l.code == 'manual')[:1]
    if not method:
        method = env['account.payment.method.line'].create({
            'journal_id': journal.id,
            'payment_method_id': env.ref('account.account_payment_method_manual_out').id,
            'name': 'Manual',
        })
    method.payment_account_id = clearing
    vendor = env['res.partner'].with_company(company).create({
        'name': prefix + ' Vendor', 'property_account_payable_id': payable.id,
    })
    return {'vendor': vendor, 'journal': journal, 'method': method,
            'purchase': purchase, 'payable': payable, 'expense': expense}


def make_bill(env, company, chief, fixture, amount):
    bill = env['account.move'].with_user(chief).with_company(company).create({
        'move_type': 'in_invoice', 'partner_id': fixture['vendor'].id,
        'journal_id': fixture['purchase'].id, 'invoice_date': fields.Date.today(),
        'invoice_line_ids': [Command.create({
            'name': 'MF03 test service', 'quantity': 1,
            'price_unit': amount, 'account_id': fixture['expense'].id,
            'tax_ids': [Command.clear()],
        })],
    })
    bill.action_post()
    return bill


def make_payment(env, company, maker, fixture, bill, amount, proof, advance=False):
    return env['account.payment'].with_user(maker).with_company(company).create({
        'payment_type': 'outbound', 'partner_type': 'supplier',
        'partner_id': fixture['vendor'].id, 'journal_id': fixture['journal'].id,
        'payment_method_line_id': fixture['method'].id,
        'currency_id': company.currency_id.id, 'amount': amount,
        'payment_proof_key': proof, 'mf03_bill_id': bill.id if bill else False,
        'mf03_is_advance': advance,
    })


@tagged('post_install', '-at_install', 'mf03')
class TestMF03VendorPayment(AccountingStudentTestCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.fixture = make_vendor_fixture(cls.env, cls.company_a)
        cls.bill = make_bill(cls.env, cls.company_a, cls.user_chief_a, cls.fixture, 1_000_000)
        cls.big_bill = make_bill(cls.env, cls.company_a, cls.user_chief_a, cls.fixture, 20_000_000)

    def _payment(self, amount, proof, bill=None, advance=False):
        return make_payment(
            self.env, self.company_a, self.user_staff_a, self.fixture,
            False if advance else (bill or self.bill), amount, proof, advance,
        )

    def _approve(self, payment):
        payment.action_submit_approval()
        payment.with_user(self.user_staff_b).action_approve_payment()
        return payment

    def _confirm(self, payment):
        return payment.with_user(self.user_chief_a).action_confirm_bank()

    def test_pending_bank_then_partial_payment(self):
        payment = self._approve(self._payment(400_000, 'BANK-001'))
        self.assertEqual(payment.approval_state, 'approved')
        self.assertEqual(payment.bank_confirmation_state, 'pending')
        self.assertEqual(payment.state, 'draft')
        self.assertFalse(payment.move_id)
        self.assertEqual(self.bill.amount_residual, 1_000_000)
        with self.assertRaises(AccessError):
            payment.action_confirm_bank()
        self._confirm(payment)
        self.assertEqual(payment.bank_confirmation_state, 'confirmed')
        self.assertEqual(payment.move_id.state, 'posted')
        self.assertEqual(payment.mf03_allocated_amount, 400_000)
        self.assertEqual(self.bill.amount_residual, 600_000)

    def test_duplicate_proof_and_retry(self):
        payment = self._approve(self._payment(400_000, 'BANK-002'))
        self._confirm(payment)
        with TestCase.assertRaises(self, (IntegrityError, ValidationError, UserError)), self.env.cr.savepoint():
            self._payment(100_000, ' bank-002 ').flush_recordset()
        self._confirm(payment)
        self.assertEqual(self.bill.amount_residual, 600_000)
        self.assertEqual(payment.mf03_allocated_amount, 400_000)

    def test_overpayment_and_separate_advance(self):
        too_much = self._payment(1_200_000, 'OVER-001')
        with self.assertRaises(UserError):
            too_much.action_submit_approval()
        self.assertEqual(too_much.approval_state, 'draft')
        advance = self._approve(self._payment(200_000, 'ADV-001', advance=True))
        self._confirm(advance)
        self.assertFalse(advance.mf03_bill_id)
        self.assertEqual(advance.mf03_allocated_amount, 0)
        self.assertEqual(self.bill.amount_residual, 1_000_000)

    def test_two_approved_requests_recheck_remaining_at_confirmation(self):
        first = self._approve(self._payment(800_000, 'RACE-001'))
        second = self._approve(self._payment(800_000, 'RACE-002'))
        self._confirm(first)
        with self.assertRaises(UserError):
            self._confirm(second)
        self.assertEqual(self.bill.amount_residual, 200_000)
        self.assertEqual(second.bank_confirmation_state, 'pending')
        self.assertFalse(second.move_id)
        self.assertEqual(first.mf03_allocated_amount + second.mf03_allocated_amount, 800_000)

    def test_lock_conflict_simulation(self):
        payment = self._approve(self._payment(800_000, 'LOCK-001'))
        cursor = self.env.cr
        original = cursor.execute

        def simulate_busy(query, *args, **kwargs):
            if isinstance(query, str) and 'account_move_line' in query and 'FOR UPDATE NOWAIT' in query:
                raise errors.LockNotAvailable('simulated competing transaction')
            return original(query, *args, **kwargs)

        with patch.object(cursor, 'execute', side_effect=simulate_busy):
            with self.assertRaisesRegex(UserError, 'Công nợ đang được phân bổ'):
                self._confirm(payment)
        self.assertEqual(payment.bank_confirmation_state, 'pending')
        self.assertEqual(self.bill.amount_residual, 1_000_000)
        self.assertFalse(payment.move_id)

    def test_threshold_maker_checker_and_native_bypass(self):
        payment = self._payment(10_000_000, 'LIMIT-001', self.big_bill)
        with self.assertRaises(UserError):
            payment.action_post()
        with self.assertRaises(AccessError):
            payment.write({'bank_confirmation_state': 'confirmed'})
        payment.action_submit_approval()
        with self.assertRaises(AccessError):
            payment.action_approve_payment()
        with self.assertRaises(AccessError):
            payment.with_user(self.user_staff_b).action_approve_payment()
        with self.assertRaises(UserError):
            payment.write({'amount': 1})
        payment.with_user(self.user_chief_a).action_approve_payment()
        self.assertEqual(payment.approval_state, 'approved')
        self.assertEqual(payment.bank_confirmation_state, 'pending')

    def test_stale_version_and_auditor(self):
        payment = self._payment(100_000, 'VERSION-001')
        version = payment.version_no
        payment.write({'amount': 120_000})
        with self.assertRaises(UserError):
            payment.action_submit_approval(expected_version=version)
        with self.assertRaises(AccessError):
            payment.with_user(self.user_auditor).action_submit_approval()
