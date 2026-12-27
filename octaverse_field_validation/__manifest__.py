{
    "name": "Octaverse Field Validation Rules",
    "summary": "Make fields required, or block a save, when a condition holds: 'no confirmed order over $10,000 "
    "without a customer PO number', with no code. Checks existing records first and logs every blocked save",
    "version": "20.0.1.0.0",
    "category": "Productivity/Administration",
    "license": "LGPL-3",
    "author": "Octaverse",
    "maintainer": "Octaverse",
    "website": "https://octaverse.live/knowledge-hub/odoo-required-fields-validation-rules",
    "support": "support@octaverse.live",
    "depends": ["mail"],
    "data": [
        "security/ir.access.csv",
        "views/validation_rule_views.xml",
        "views/menus.xml",
    ],
    "assets": {"web.assets_backend": ["octaverse_field_validation/static/src/scss/field_validation.scss"]},
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}
