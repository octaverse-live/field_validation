from odoo import api, models

SKIP_PREFIXES = ("ir.", "base.", "bus.", "mail.", "res.users", "validation.rule", "web_", "auth_", "iap.", "res.groups")


class Base(models.AbstractModel):
    _inherit = "base"

    def _fvr_check(self, records, vals=None):
        if not records or self.env.su or "validation.rule" not in self.env or self._transient \
                or self._name.startswith(SKIP_PREFIXES) or self.env.context.get("fvr_skip"):
            return
        Rule = self.env["validation.rule"]
        if self._name not in Rule._fvr_models():
            return
        rule_ids = Rule._fvr_rule_ids(self._name)
        if rule_ids:
            Rule.sudo().browse(rule_ids)._fvr_enforce(records.sudo(), vals)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        self._fvr_check(records)
        return records

    def write(self, vals):
        res = super().write(vals)
        self._fvr_check(self, vals)
        return res
