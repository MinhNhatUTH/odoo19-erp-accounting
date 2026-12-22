{
    "name": "ERP Accounting Student",
    "summary": "Ke toan (Odoo 19.0): 5 luong nghiep vu + 2 task AI noi bo",
    "version": "19.0.1.0.0",
    "category": "Accounting/Accounting",
    "license": "LGPL-3",
    "author": "Group G",
    "depends": ["base", "account"],
    "data": [
        "security/groups.xml",
        "security/ir.model.access.csv",
        "security/rules.xml",
        "views/student_views.xml",
    ],
    "demo": [
        "demo/student_demo.xml",
    ],
    "installable": True,
    "application": False,
}
