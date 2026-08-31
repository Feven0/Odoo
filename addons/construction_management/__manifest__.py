{
    "name": "Construction Management",
    "version": "18.0.1.0.0",
    "summary": "Construction ERP: projects, material requisitions with multi-stage "
               "approvals, procurement, inventory, CRM & sales for a construction company.",
    "description": """
Cornerstone Construction Management
===================================
Adds a construction operations layer on top of the standard Odoo apps:

* Construction projects (type, client, site, contract value, site engineers).
* Material Requisition workflow with multi-stage approvals
  (Site Engineer -> Project Manager -> Procurement) that generates RFQs.
* High-value quotation approval for Sales.
* Role-based security groups, record rules, managerial dashboard & reports.

Standard capabilities (CRM, Sales, Purchase double validation, Inventory,
Project) are reused via configuration instead of custom code wherever possible.
""",
    "category": "Services/Construction",
    "license": "LGPL-3",
    "author": "Cornerstone IT",
    "website": "https://example.com",
    "depends": [
        "base",
        "mail",
        "board",
        "project",
        "hr_timesheet",
        "stock",
        "purchase",
        "mrp",
        "sale_management",
        "crm",
        "account",
    ],
    "data": [
        "security/construction_security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "data/company_config.xml",
        "data/mail_templates.xml",
        "data/users.xml",
        "report/requisition_report.xml",
        "report/requisition_templates.xml",
        "report/sale_proforma_report.xml",
        "report/sale_proforma_templates.xml",
        "views/config_settings_views.xml",
        "views/material_requisition_views.xml",
        "views/construction_project_views.xml",
        "views/sale_order_views.xml",
        "views/res_company_views.xml",
        "views/dashboard_views.xml",
        "views/menus.xml",
        "data/business_model_data.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "construction_management/static/src/dashboard/dashboard.scss",
            "construction_management/static/src/dashboard/dashboard.js",
            "construction_management/static/src/dashboard/dashboard.xml",
        ],
    },
    "application": True,
    "installable": True,
}
