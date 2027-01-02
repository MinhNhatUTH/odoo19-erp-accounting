{
    'name': 'ERP Accounting Student',
    'version': '19.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Group G Custom Accounting Core (3 Roles, Version Lock, Audit) & Local AI Proposals',
    'author': 'Group G',
    'license': 'LGPL-3',
    'depends': ['base', 'account'],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'security/rules.xml',
        'views/student_views.xml',
        'views/payment_mf03_views.xml',
    ],
    'demo': [
        'demo/student_demo.xml',
    ],
    'installable': True,
    'application': False,
}