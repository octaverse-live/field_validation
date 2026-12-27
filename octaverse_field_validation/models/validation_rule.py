import logging

import odoo
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.safe_eval import datetime as safe_datetime, safe_eval, time as safe_time
from dateutil.relativedelta import relativedelta

_logger = logging.getLogger(__name__)

NUMERIC = ("integer", "float", "monetary")
CHECK_LIMIT = 5000


class ValidationRule(models.Model):
    _name = "validation.rule"
    _description = "Field Validation Rule"
    _inherit = ["mail.thread"]
    _order = "sequence, id"

    name = fields.Char(string="Rule", required=True, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    sequence = fields.Integer(default=10)
    model_id = fields.Many2one("ir.model", string="Applies To", required=True, ondelete="cascade", index=True,
                               domain=[("transient", "=", False)], tracking=True)
    model_name = fields.Char(related="model_id.model", store=True, index=True, string="Model Name")
    trigger = fields.Selection([("state", "When a status is set"), ("save", "On every save")], required=True,
                               default="state", string="Check", tracking=True)
    state_field_id = fields.Many2one("ir.model.fields", string="Status Field", ondelete="cascade",
                                     domain="[('model_id', '=', model_id), ('ttype', '=', 'selection'), "
                                            "('store', '=', True)]")
    state_value_ids = fields.Many2many("ir.model.fields.selection", string="Is Set To",
                                       domain="[('field_id', '=', state_field_id)]")
    domain = fields.Char(string="Only When", default="[]",
                         help="Leave empty to check every record. For example: Total is over 10,000.")
    required_field_ids = fields.Many2many(
        "ir.model.fields", "validation_rule_required_field_rel", "rule_id", "field_id", string="Required Fields",
        domain="[('model_id', '=', model_id), ('store', '=', True), "
               "('ttype', 'not in', ('binary', 'reference', 'properties', 'properties_definition', 'json'))]",
        help="Fields that must be filled in. Numbers must not be zero, check boxes must be ticked, lines must "
             "exist. Leave empty to block the save whenever the condition holds.")
    message = fields.Text(string="Message", required=True, translate=True,
                          help="What the user sees, followed by the record and the missing fields.")
    exempt_group_ids = fields.Many2many("res.groups", string="Who Can Skip It",
                                        help="Members of these groups are never blocked by this rule.")
    company_ids = fields.Many2many("res.company", string="Companies", help="Empty: every company.")
    hit_ids = fields.One2many("validation.rule.hit", "rule_id", string="Blocked Saves")
    hit_count = fields.Integer(string="Blocked", compute="_compute_hit_count")
    summary = fields.Char(compute="_compute_summary", string="What It Checks")

    @api.depends("hit_ids")
    def _compute_hit_count(self):
        data = dict(self.env["validation.rule.hit"]._read_group(
            [("rule_id", "in", self.ids)], ["rule_id"], ["__count"]))
        for rule in self:
            rule.hit_count = data.get(rule, 0)

    @api.depends("trigger", "state_field_id", "state_value_ids", "required_field_ids", "domain")
    def _compute_summary(self):
        for rule in self:
            when = ""
            if rule.trigger == "state" and rule.state_field_id:
                when = self.env._("When %(f)s is set to %(v)s", f=rule.state_field_id.field_description,
                                  v=", ".join(rule.state_value_ids.mapped("name")))
            elif rule.trigger == "save":
                when = self.env._("On every save")
            need = ", ".join(rule.required_field_ids.mapped("field_description")) or self.env._("blocked")
            rule.summary = f"{when}: {need}" if when else need

    @api.onchange("model_id")
    def _onchange_model_id(self):
        self.state_field_id = False
        self.state_value_ids = False
        self.required_field_ids = False
        if self.model_id:
            state = self.env["ir.model.fields"].search([("model_id", "=", self.model_id.id), ("name", "=", "state"),
                                                        ("ttype", "=", "selection")], limit=1)
            self.state_field_id = state
            if not state:
                self.trigger = "save"

    @api.onchange("state_field_id")
    def _onchange_state_field(self):
        self.state_value_ids = self.state_value_ids.filtered(lambda v: v.field_id == self.state_field_id)

    @api.constrains("trigger", "state_field_id", "state_value_ids", "model_id", "required_field_ids", "domain")
    def _check_rule(self):
        for rule in self:
            if rule.trigger == "state" and (not rule.state_field_id or not rule.state_value_ids):
                raise ValidationError(self.env._("Choose the status field and at least one value for “%s”.",
                                                 rule.name))
            if rule.state_field_id and rule.state_field_id.model_id != rule.model_id:
                raise ValidationError(self.env._("The status field must belong to the model the rule applies to."))
            if rule.required_field_ids.filtered(lambda f: f.model_id != rule.model_id):
                raise ValidationError(self.env._("Required fields must belong to the model the rule applies to."))
            try:
                dom = safe_eval(rule.domain or "[]", rule._eval_context())
                self.env[rule.model_name].search(dom, limit=1)
            except Exception as e:  # noqa: BLE001
                raise ValidationError(self.env._("The condition of “%(r)s” is not valid: %(e)s", r=rule.name,
                                                 e=e)) from e

    # ------------------------------------------------------------------ cache
    @api.model
    @api.ormcache("model_name")
    def _fvr_rule_ids(self, model_name):
        return tuple(self.sudo().with_context(active_test=True).search([("model_name", "=", model_name)]).ids)

    @api.model
    @api.ormcache()
    def _fvr_models(self):
        return frozenset(self.sudo().search([]).mapped("model_name"))

    @api.model_create_multi
    def create(self, vals_list):
        rules = super().create(vals_list)
        self.env.transaction.invalidate_ormcache()
        return rules

    def write(self, vals):
        res = super().write(vals)
        self.env.transaction.invalidate_ormcache()
        return res

    def unlink(self):
        res = super().unlink()
        self.env.transaction.invalidate_ormcache()
        return res

    # ------------------------------------------------------------------ evaluation
    def _eval_context(self):
        return {"uid": self.env.uid, "user": self.env.user, "context_today": lambda: fields.Date.context_today(self),
                "datetime": safe_datetime, "time": safe_time, "relativedelta": relativedelta}

    @api.model
    def _fvr_is_empty(self, record, field):
        value = record[field.name]
        if field.ttype in NUMERIC or field.ttype == "boolean":
            return not value
        if isinstance(value, str):
            return not value.strip()
        return not value

    def _fvr_targets(self, records, vals=None):
        """Records this rule must check, for a create (vals None) or a write of vals."""
        self.ensure_one()
        if self.company_ids and "company_id" in records._fields:
            records = records.filtered(lambda r: not r.company_id or r.company_id in self.company_ids)
        if self.trigger == "state":
            fname = self.state_field_id.name
            if vals is not None and fname not in vals:
                return records.browse()
            values = set(self.state_value_ids.mapped("value"))
            records = records.filtered(lambda r: r[fname] in values)
        if not records:
            return records
        domain = safe_eval(self.domain or "[]", self._eval_context())
        return records.filtered_domain(domain) if domain else records

    def _fvr_missing(self, record):
        return [f for f in self.required_field_ids if self._fvr_is_empty(record, f)]

    def _fvr_enforce(self, records, vals=None):
        user = self.env.user
        problems = []
        for rule in self:
            if rule.exempt_group_ids and rule.exempt_group_ids & user.all_group_ids:
                continue
            for record in rule._fvr_targets(records, vals):
                missing = rule._fvr_missing(record)
                if missing or not rule.required_field_ids:
                    problems.append((rule, record, missing))
        if not problems:
            return
        self._fvr_log(problems)
        lines = []
        for rule in dict.fromkeys(p[0] for p in problems):
            lines.append(rule.message.strip())
            for _r, record, missing in [p for p in problems if p[0] == rule][:10]:
                if missing:
                    lines.append(self.env._("• %(rec)s: %(fields)s", rec=record.display_name or record._description,
                                            fields=", ".join(missing_f.field_description for missing_f in missing)))
                else:
                    lines.append(f"• {record.display_name or record._description}")
            lines.append("")
        raise ValidationError("\n".join(lines).strip())

    # ------------------------------------------------------------------ log (survives the rollback)
    @api.model
    def _fvr_log(self, problems):
        rows = [(rule.id, record._name, record.id or None, (record.display_name or "")[:250], self.env.uid,
                 ", ".join(f.field_description for f in missing)[:250] or None)
                for rule, record, missing in problems]
        sql = ("INSERT INTO validation_rule_hit (rule_id, model, res_id, record_name, user_id, missing, "
               "create_uid, write_uid, create_date, write_date) VALUES " +
               ", ".join(["(%s, %s, %s, %s, %s, %s, %s, %s, now() at time zone 'UTC', now() at time zone 'UTC')"] * len(rows)))
        params = [v for row in rows for v in (*row, self.env.uid, self.env.uid)]
        try:
            if odoo.modules.module.current_test:
                self.env.cr.execute(sql, params)
            else:
                with self.pool.cursor() as cr:
                    cr.execute(sql, params)
        except Exception:  # noqa: BLE001 - the log must never hide the real message
            _logger.exception("Field Validation Rules: could not log a blocked save")

    # ------------------------------------------------------------------ actions
    def _fvr_existing(self):
        """Existing records that this rule would block today."""
        self.ensure_one()
        Model = self.env[self.model_name].with_context(active_test=False)
        domain = safe_eval(self.domain or "[]", self._eval_context())
        if self.trigger == "state":
            domain = domain + [(self.state_field_id.name, "in", self.state_value_ids.mapped("value"))]
        if self.company_ids and "company_id" in Model._fields:
            domain = domain + ["|", ("company_id", "=", False), ("company_id", "in", self.company_ids.ids)]
        records = Model.search(domain, limit=CHECK_LIMIT)
        if not self.required_field_ids:
            return records
        return records.filtered(lambda r: self._fvr_missing(r))

    def action_check_existing(self):
        self.ensure_one()
        found = self._fvr_existing()
        if not found:
            return {"type": "ir.actions.client", "tag": "display_notification",
                    "params": {"type": "success", "title": self.env._("Nothing to fix"),
                               "message": self.env._("No existing %s would be blocked by this rule.",
                                                     self.model_id.name)}}
        return {"type": "ir.actions.act_window", "res_model": self.model_name,
                "name": self.env._("%(n)s would be blocked: %(r)s", n=len(found), r=self.name),
                "domain": [("id", "in", found.ids)], "view_mode": "list,form",
                "context": {"active_test": False}}

    def action_open_hits(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("octaverse_field_validation.action_validation_rule_hit")
        action["domain"] = [("rule_id", "=", self.id)]
        action["context"] = {}
        return action

    def action_add_examples(self):
        """Header button: called with the selected records (or none); they are ignored."""
        self = self.browse()
        Field = self.env["ir.model.fields"]
        Sel = self.env["ir.model.fields.selection"]

        def field(model, name):
            return Field._get(model, name)

        examples = []
        if "sale.order" in self.env:
            examples.append(dict(
                name="Orders over 10,000 need the customer's PO number", model="sale.order", trigger="state",
                state=("state", ["sale"]), domain="[('amount_total', '>', 10000)]",
                required=["client_order_ref", "payment_term_id"],
                message="Orders over 10,000 can't be confirmed without the customer's PO number (Customer "
                        "Reference) and payment terms."))
        if "account.move" in self.env:
            examples.append(dict(
                name="Vendor bills need the vendor's invoice number", model="account.move", trigger="state",
                state=("state", ["posted"]), domain="[('move_type', 'in', ['in_invoice', 'in_refund'])]",
                required=["ref"], message="Add the vendor's invoice number (Bill Reference) before posting a bill."))
        if "purchase.order" in self.env:
            examples.append(dict(
                name="Purchases over 5,000 need a reason", model="purchase.order", trigger="state",
                state=("state", ["purchase"]), domain="[('amount_total', '>', 5000)]", required=["note"],
                message="Write why this purchase is needed (Terms and Conditions note) before confirming orders "
                        "over 5,000."))
        examples.append(dict(
            name="Customers need an email address", model="res.partner", trigger="save", state=None,
            domain="[('customer_rank', '>', 0), ('parent_id', '=', False)]", required=["email"],
            message="Customers need an email address, so invoices and quotations can be sent."))
        created = self.browse()
        for ex in examples:
            if self.with_context(active_test=False).search_count([("name", "=", ex["name"])]):
                continue
            model = self.env["ir.model"]._get(ex["model"])
            vals = {"name": ex["name"], "model_id": model.id, "trigger": ex["trigger"], "domain": ex["domain"],
                    "message": ex["message"], "active": False,
                    "required_field_ids": [(6, 0, [field(ex["model"], f).id for f in ex["required"]])]}
            if ex["state"]:
                sf = field(ex["model"], ex["state"][0])
                vals["state_field_id"] = sf.id
                vals["state_value_ids"] = [(6, 0, Sel.search([("field_id", "=", sf.id),
                                                               ("value", "in", ex["state"][1])]).ids)]
            created |= self.create(vals)
        if not created:
            raise UserError(self.env._("The examples are already there (look under Archived)."))
        return {"type": "ir.actions.act_window", "res_model": "validation.rule", "name": self.env._("Examples"),
                "view_mode": "list,form", "domain": [("id", "in", created.ids)], "context": {"active_test": False}}


class ValidationRuleHit(models.Model):
    _name = "validation.rule.hit"
    _description = "Blocked Save"
    _order = "create_date desc, id desc"
    _rec_name = "record_name"

    rule_id = fields.Many2one("validation.rule", string="Rule", required=True, index=True, ondelete="cascade")
    model = fields.Char(required=True)
    model_label = fields.Char(string="Document Type", compute="_compute_model_label")
    res_id = fields.Integer(string="Record ID")
    record_name = fields.Char(string="Record")
    user_id = fields.Many2one("res.users", string="User", index=True, ondelete="set null")
    missing = fields.Char(string="Missing")
    create_date = fields.Datetime(string="When", readonly=True)

    def _compute_model_label(self):
        for hit in self:
            hit.model_label = self.env["ir.model"]._get(hit.model).name if hit.model in self.env else hit.model

    def action_open_record(self):
        self.ensure_one()
        if not self.res_id or self.model not in self.env or not self.env[self.model].browse(self.res_id).exists():
            raise UserError(self.env._("This record no longer exists (it may never have been saved)."))
        return {"type": "ir.actions.act_window", "res_model": self.model, "res_id": self.res_id,
                "view_mode": "form", "target": "current"}
