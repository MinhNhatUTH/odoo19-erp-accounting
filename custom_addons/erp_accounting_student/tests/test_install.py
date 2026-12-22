from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInstall(TransactionCase):
    def test_module_and_dependencies_installed(self):
        modules = self.env["ir.module.module"].search(
            [("name", "in", ["base", "account", "erp_accounting_student"])]
        )
        states = {m.name: m.state for m in modules}
        self.assertEqual(states.get("base"), "installed")
        self.assertEqual(states.get("account"), "installed")
        self.assertEqual(states.get("erp_accounting_student"), "installed")

    def test_group_student_exists(self):
        group = self.env.ref("erp_accounting_student.group_student")
        base_user = self.env.ref("base.group_user")
        self.assertTrue(group.exists())
        self.assertIn(base_user, group.implied_ids)

    def test_native_accounting_models_available(self):
        for model_name in (
            "account.move",
            "account.move.line",
            "account.payment",
            "account.bank.statement.line",
        ):
            self.assertIn(model_name, self.env)
