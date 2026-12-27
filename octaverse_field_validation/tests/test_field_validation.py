from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestFieldValidation(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Rule = cls.env["validation.rule"]
        cls.Field = cls.env["ir.model.fields"]
        groups = [cls.env.ref("base.group_user").id, cls.env.ref("base.group_partner_manager").id]
        if "sale.order" in cls.env:
            groups.append(cls.env.ref("sales_team.group_sale_salesman_all_leads").id)
        cls.user = cls.env["res.users"].create({
            "name": "FVR Rep", "login": "fvr_rep", "email": "fvr@example.com", "group_ids": [Command.set(groups)]})
        cls.manager_group = cls.env["res.groups"].create({"name": "FVR Skip"})

    def rule(self, model, required=(), trigger="save", state=None, domain="[]", **kw):
        vals = {"name": f"FVR {model} {required}", "model_id": self.env["ir.model"]._get(model).id, "trigger": trigger,
                "domain": domain, "message": "Fill these in.",
                "required_field_ids": [Command.set([self.Field._get(model, f).id for f in required])]}
        if state:
            sf = self.Field._get(model, state[0])
            vals["state_field_id"] = sf.id
            vals["state_value_ids"] = [Command.set(self.env["ir.model.fields.selection"].search(
                [("field_id", "=", sf.id), ("value", "in", state[1])]).ids)]
        vals.update(kw)
        return self.Rule.create(vals)

    def test_save_rule_on_partner(self):
        self.rule("res.partner", ["email"], domain="[('name', 'ilike', 'FVR')]")
        Partner = self.env["res.partner"].with_user(self.user)
        with self.assertRaises(ValidationError) as err:
            Partner.create({"name": "FVR Harbor Point", "is_company": True})
        self.assertIn("Email", str(err.exception))
        self.assertIn("FVR Harbor Point", str(err.exception))
        Partner.create({"name": "FVR Summit", "is_company": True, "email": "ap@summit.example"})
        Partner.create({"name": "Jane Doe"})

    def test_blank_text_counts_as_empty(self):
        self.rule("res.partner", ["ref"], domain="[('name', 'ilike', 'FVR')]")
        with self.assertRaises(ValidationError):
            self.env["res.partner"].with_user(self.user).create({"name": "FVR Blank", "is_company": True, "ref": "   "})

    def test_x2many_required(self):
        self.rule("res.partner", ["category_id"], domain="[('name', 'ilike', 'FVR')]")
        Partner = self.env["res.partner"].with_user(self.user)
        with self.assertRaises(ValidationError):
            Partner.create({"name": "FVR No Tag", "is_company": True})
        tag = self.env["res.partner.category"].create({"name": "FVR VIP"})
        Partner.create({"name": "FVR Tagged", "is_company": True, "category_id": [Command.set(tag.ids)]})

    def test_block_rule_without_fields(self):
        self.rule("res.partner", [], domain="[('name', 'ilike', 'test account')]")
        with self.assertRaises(ValidationError):
            self.env["res.partner"].with_user(self.user).create({"name": "Test Account 4"})

    def test_existing_record_edit(self):
        partner = self.env["res.partner"].create({"name": "FVR Old Co", "is_company": True})
        self.rule("res.partner", ["email"], domain="[('name', 'ilike', 'FVR')]")
        with self.assertRaises(ValidationError):
            partner.with_user(self.user).write({"phone": "+1 415 555 0100"})
        partner.with_user(self.user).write({"phone": "+1 415 555 0100", "email": "old@co.example"})

    def test_exempt_group_and_superuser(self):
        self.rule("res.partner", ["email"], domain="[('name', 'ilike', 'FVR')]",
                  exempt_group_ids=[Command.set(self.manager_group.ids)])
        with self.assertRaises(ValidationError):
            self.env["res.partner"].with_user(self.user).create({"name": "FVR A", "is_company": True})
        self.env["res.partner"].sudo().create({"name": "FVR B", "is_company": True})
        self.user.group_ids = [Command.link(self.manager_group.id)]
        self.env["res.partner"].with_user(self.user).create({"name": "FVR C", "is_company": True})

    def test_inactive_rule_and_cache(self):
        rule = self.rule("res.partner", ["email"], domain="[('name', 'ilike', 'FVR')]")
        rule.active = False
        self.env["res.partner"].with_user(self.user).create({"name": "FVR D", "is_company": True})
        rule.active = True
        with self.assertRaises(ValidationError):
            self.env["res.partner"].with_user(self.user).create({"name": "FVR E", "is_company": True})

    def test_company_restriction(self):
        other = self.env["res.company"].create({"name": "FVR Other Co"})
        self.rule("res.partner", ["email"], domain="[('name', 'ilike', 'FVR')]", company_ids=[Command.set(other.ids)])
        self.env["res.partner"].with_user(self.user).create(
            {"name": "FVR F", "is_company": True, "company_id": self.env.company.id})

    def test_log_and_check_existing(self):
        rule = self.rule("res.partner", ["email"], domain="[('name', 'ilike', 'FVRX')]")
        old = self.env["res.partner"].sudo().create({"name": "FVRX Legacy", "is_company": True})
        self.assertEqual(rule._fvr_existing(), old)
        self.assertEqual(rule.action_check_existing()["domain"], [("id", "in", old.ids)])
        try:  # not assertRaises: it rolls back the log with it
            self.env["res.partner"].with_user(self.user).create({"name": "FVRX New", "is_company": True})
        except ValidationError:
            pass
        rule.invalidate_recordset()
        self.assertEqual(rule.hit_count, 1)
        self.assertEqual(rule.hit_ids.user_id, self.user)
        self.assertEqual(rule.hit_ids.missing, "Email")

    def test_invalid_domain(self):
        with self.assertRaises(ValidationError):
            self.rule("res.partner", ["email"], domain="[('no_such_field', '=', 1)]")

    def test_state_rule_on_sale_order(self):
        if "sale.order" not in self.env:
            self.skipTest("Sales not installed")
        self.rule("sale.order", ["client_order_ref"], trigger="state", state=("state", ["sale"]),
                  domain="[('amount_total', '>', 10000)]")
        product = self.env["product.product"].create({"name": "FVR Desk", "list_price": 1000, "taxes_id": False})
        customer = self.env["res.partner"].create({"name": "FVR Customer"})
        SO = self.env["sale.order"].with_user(self.user)

        def order(qty):
            return SO.create({"partner_id": customer.id, "order_line": [
                Command.create({"product_id": product.id, "product_uom_qty": qty, "price_unit": 1000, "tax_ids": False})]})

        big, small = order(12), order(3)
        small.action_confirm()
        self.assertEqual(small.state, "sale")
        with self.assertRaises(ValidationError) as err:
            big.action_confirm()
        self.assertIn("Customer Reference", str(err.exception))
        big.client_order_ref = "PO-4471"
        big.action_confirm()
        self.assertEqual(big.state, "sale")
        # editing another field of a confirmed order doesn't trigger the status rule
        small.write({"note": "Deliver to the loading dock"})

    def test_examples(self):
        action = self.Rule.action_add_examples()
        rules = self.Rule.with_context(active_test=False).search(action["domain"])
        self.assertTrue(rules)
        self.assertFalse(any(rules.mapped("active")))

    def test_state_rule_on_vendor_bill(self):
        if "account.move" not in self.env:
            self.skipTest("Invoicing not installed")
        self.rule("account.move", ["ref"], trigger="state", state=("state", ["posted"]),
                  domain="[('move_type', '=', 'in_invoice')]")
        self.env.company.write({f: False for f in ("tol_block_post", "dup_block_post") if f in self.env.company._fields})
        vendor = self.env["res.partner"].create({"name": "FVR Vendor"})
        accountant = self.env["res.users"].create({
            "name": "FVR AP", "login": "fvr_ap", "email": "ap@example.com",
            "group_ids": [Command.set([self.env.ref("base.group_user").id, self.env.ref("account.group_account_invoice").id])]})
        bill = self.env["account.move"].with_user(accountant).create({
            "move_type": "in_invoice", "partner_id": vendor.id, "invoice_date": "2026-12-01",
            "invoice_line_ids": [Command.create({"name": "Chairs", "quantity": 1, "price_unit": 500, "tax_ids": False})]})
        with self.assertRaises(ValidationError) as err:
            bill.action_post()
        self.assertIn("Reference", str(err.exception))
        bill.ref = "SU-77812"
        bill.action_post()
        self.assertEqual(bill.state, "posted")
