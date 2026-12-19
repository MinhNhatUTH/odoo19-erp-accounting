{
    "name": "ERP Accounting Student",
    "summary": "Ke toan: 5 luong nghiep vu + 2 task AI (do an Odoo 19)",
    "version": "19.0.1.0.0",
    "license": "LGPL-3",
    "author": "Group G",
    "depends": ["base", "account"],
    "data": [
        "security/groups.xml",
        # Khi có model đầu tiên, thêm "security/ir.model.access.csv" SAU groups.xml
    ],
    "installable": True,
    "application": False,
}