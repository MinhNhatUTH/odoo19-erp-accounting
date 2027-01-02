"""Run only in a disposable DB named erp_acc_mf03_race, via Odoo shell.
Unlike TransactionCase, worker cursors here use two independent PostgreSQL
transactions. The fixtures are committed before starting them.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

from odoo import api, Command
from odoo.exceptions import UserError
from odoo.addons.erp_accounting_student.tests.test_mf03_vendor_payment import (
    make_vendor_fixture, make_bill, make_payment,
)

if env.cr.dbname != 'erp_acc_mf03_race':
    raise RuntimeError('Use only the disposable erp_acc_mf03_race database.')

suffix = uuid4().hex[:10]
currency = env.ref('base.VND')
currency.active = True
company = env['res.company'].create({'name': 'MF03 race ' + suffix, 'currency_id': currency.id})
company_id = company.id
staff = env.ref('erp_accounting_student.group_accountant_staff')
chief = env.ref('erp_accounting_student.group_chief_accountant')
base = env.ref('base.group_user')

def make_user(label, group):
    login = f'{label}.{suffix}@mf03.test'
    return env['res.users'].with_context(no_reset_password=True).create({
        'name': label, 'login': login, 'email': login,
        'company_id': company_id, 'company_ids': [Command.set([company_id])],
        'group_ids': [Command.set([base.id, group.id])],
    })

maker = make_user('maker', staff)
chief_a = make_user('chief-a', chief)
chief_b = make_user('chief-b', chief)
env['ir.config_parameter'].set_param('erp_accounting_student.feature_enabled', 'True')
env['ir.config_parameter'].set_param('erp_accounting_student.approval_threshold', '10000000.0')
fixture = make_vendor_fixture(env, company, 'MF03 ' + suffix)
bill = make_bill(env, company, chief_a, fixture, 1_000_000)
first = make_payment(env, company, maker, fixture, bill, 800_000, suffix + '-A')
second = make_payment(env, company, maker, fixture, bill, 800_000, suffix + '-B')
first.action_submit_approval()
second.action_submit_approval()
first.with_user(chief_a).action_approve_payment()
second.with_user(chief_b).action_approve_payment()
bill_id, first_id, second_id = bill.id, first.id, second.id
chief_a_id, chief_b_id = chief_a.id, chief_b.id
registry = env.registry
env.cr.commit()  # Intentional: isolated disposable DB only.

first_locked = Event()
second_attempted = Event()

def worker_a():
    with registry.cursor() as cr:
        local = api.Environment(cr, chief_a_id, {'allowed_company_ids': [company_id]})
        cr.execute('SELECT pg_backend_pid()')
        pid = cr.fetchone()[0]
        local['account.payment'].browse(first_id).action_confirm_bank()
        # A has changed the debt but has NOT committed; B must hit NOWAIT.
        first_locked.set()
        if not second_attempted.wait(45):
            raise RuntimeError('B did not finish while A held the debt lock.')
        cr.commit()
        return pid, 'SUCCESS'

def worker_b():
    if not first_locked.wait(45):
        raise RuntimeError('A did not acquire the debt lock.')
    try:
        with registry.cursor() as cr:
            local = api.Environment(cr, chief_b_id, {'allowed_company_ids': [company_id]})
            cr.execute('SELECT pg_backend_pid()')
            pid = cr.fetchone()[0]
            try:
                local['account.payment'].browse(second_id).action_confirm_bank()
            except UserError as exc:
                cr.rollback()
                if 'Công nợ đang được phân bổ' not in str(exc):
                    raise
                return pid, 'BLOCKED: ' + str(exc)
            raise AssertionError('B should not succeed while A holds the shared debt lock.')
    finally:
        second_attempted.set()

with ThreadPoolExecutor(max_workers=2) as pool:
    fa = pool.submit(worker_a)
    fb = pool.submit(worker_b)
    a_result = fa.result(timeout=100)
    b_result = fb.result(timeout=100)
assert a_result[0] != b_result[0], (a_result, b_result)
assert a_result[1] == 'SUCCESS'
assert b_result[1].startswith('BLOCKED')

# New transaction: assert final committed state, then retry B safely.
with registry.cursor() as cr:
    local = api.Environment(cr, chief_b_id, {'allowed_company_ids': [company_id]})
    b = local['account.payment'].browse(second_id)
    a = local['account.payment'].browse(first_id)
    debt = local['account.move'].browse(bill_id)
    assert a.bank_confirmation_state == 'confirmed'
    assert b.bank_confirmation_state == 'pending'
    assert not b.move_id
    assert debt.amount_residual == 200_000, debt.amount_residual
    assert a.mf03_allocated_amount + b.mf03_allocated_amount == 800_000
    try:
        b.action_confirm_bank()
    except UserError as exc:
        assert 'vượt dư nợ' in str(exc), str(exc)
    else:
        raise AssertionError('B must still fail after A commits.')

print('A:', a_result)
print('B:', b_result)
print('MF03_RACE PASS: 2 distinct PostgreSQL connections; 1 success, 1 blocked; allocated=800000; residual=200000')
