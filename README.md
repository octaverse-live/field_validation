<p align="center"><img src="octaverse_field_validation/static/description/banner.png" alt="Odoo Required Fields and Validation Rules: Conditional Required Fields Without Code in Odoo 20" width="100%"></p>

# Odoo Required Fields and Validation Rules: Conditional Required Fields Without Code in Odoo 20

Make fields required, or block a save, when a status is set or a condition holds, with no code.

Octaverse Field Validation Rules is a free, open-source module by [Octaverse](https://octaverse.live) for Odoo 20 Community and Enterprise.

> **Step-by-step guide:** [required fields and validation rules in Odoo 20](https://octaverse.live/knowledge-hub/odoo-required-fields-validation-rules), with screenshots, a 2:27 video walkthrough and a free [Validation Rule Planner (Excel)](https://github.com/octaverse-live/knowledge-hub/raw/refs/heads/main/Validation_Rule_Planner.xlsx).

## Screenshots

<p align="center"><img src="octaverse_field_validation/static/description/screenshots/02.jpg" alt="Odoo 20 Field Validation Rules: A rule: confirmed orders over $10,000 need the customer's PO number" width="100%"><br><em>A rule: confirmed orders over $10,000 need the customer's PO number</em></p>

<p align="center"><img src="octaverse_field_validation/static/description/screenshots/04.jpg" alt="Odoo 20 Field Validation Rules: Existing records the rule would block" width="100%"><br><em>Existing records the rule would block</em></p>

<p align="center"><img src="octaverse_field_validation/static/description/screenshots/06.jpg" alt="Odoo 20 Field Validation Rules: Confirming without the PO number: blocked" width="100%"><br><em>Confirming without the PO number: blocked</em></p>

<p align="center"><img src="octaverse_field_validation/static/description/screenshots/11.jpg" alt="Odoo 20 Field Validation Rules: Blocked saves by rule and user" width="100%"><br><em>Blocked saves by rule and user</em></p>

## Features

- **Rules on any document**: sales orders, invoices and bills, purchase orders, contacts, products, tasks, any model.
- **When it checks**: when a status field is set to chosen values (e.g. Sales Order, Posted, Done), or on every save.
- **Only when**: an optional condition built with Odoo's filter editor (e.g. Total over 10,000, Vendor bills only).
- **Required fields**: text must not be blank, numbers not zero, check boxes ticked, lines present. A rule with no
  required fields blocks the save whenever the condition holds.
- **Your message**, followed by each blocked record and its missing fields.
- **Who can skip it**: groups that are never blocked. Code running as the superuser is not checked.
- **Checked on the server**: imports, other apps and the API follow the same rules as the form.
- **Check Existing Records**: lists the records a rule would block today, before you switch it on.
- **Blocked Saves** log (list and pivot): the rule, record, missing fields, user and time. Written on a separate
  connection, so it survives the cancelled save.
- **Add Examples**: ready-made rules, switched off, for the apps you have.

## Configuration

*Settings › Validation Rules › Rules* (administrators). Rules can be limited to some companies.

## Next to Odoo's required fields

Odoo can make a field required for every record, or required in a view with Studio (Enterprise). Automation rules can
block a save only with Python code. This app adds required-when-it-matters rules, with no code, checked on the server.

## License

LGPL-3.

## In the guide

The guide walks through a real scenario in Odoo 20. Jump to:

- [What Odoo Does](https://octaverse.live/knowledge-hub/odoo-required-fields-validation-rules#native)
- [The Rules](https://octaverse.live/knowledge-hub/odoo-required-fields-validation-rules#rules)
- [A Rule, No Code](https://octaverse.live/knowledge-hub/odoo-required-fields-validation-rules#rule)
- [Check Before Switching On](https://octaverse.live/knowledge-hub/odoo-required-fields-validation-rules#check)

## FAQ

### How do I make a field required only when an order is confirmed in Odoo?

Create a validation rule on Sales Orders that checks when Status is set to Sales Order, add a condition such as Total over 10,000 if needed, and pick the required fields. Confirming without them is blocked.

### Does a validation rule also apply to imports?

Yes. Rules are checked on the server when records are created or saved, so imports, other apps and the API follow them. Code running as the superuser is not checked.

### Does it work on Odoo Community?

Yes. It depends on Discuss (mail) only.

## Requirements

- Odoo 20.0, Community or Enterprise (tested on both)
- Depends on: Discuss

## Installation

1. Clone the repository (`git clone -b 20.0 https://github.com/octaverse-live/field-validation.git`) and add it to your addons path, or install the
   module from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/octaverse_field_validation).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **Octaverse Field Validation Rules** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i octaverse_field_validation --test-tags /octaverse_field_validation --stop-after-init
```

13 automated tests, run on Odoo 20 Community and Enterprise.

## Support

Questions and bug reports: open an issue in this repository or write to
[support@octaverse.live](mailto:support@octaverse.live). More Odoo guides on the [Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

## License

LGPL-3.
