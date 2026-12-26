from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestInstall(TransactionCase):
    def test_module_and_all_groups_installed(self):
        expected_xml_ids = [
            'erp_accounting_student.res_groups_privilege_student_accounting',
            'erp_accounting_student.group_student',
            'erp_accounting_student.group_auditor',
            'erp_accounting_student.group_accountant_staff',
            'erp_accounting_student.group_chief_accountant',
        ]
        for xml_id in expected_xml_ids:
            rec = self.env.ref(xml_id, raise_if_not_found=False)
            self.assertTrue(rec, f"Expected XML ID {xml_id} must be installed")
