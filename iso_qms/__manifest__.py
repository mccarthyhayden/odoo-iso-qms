# -*- coding: utf-8 -*-
{
    'name': "ISO QMS",
    'summary': """Quality Management System Documentation and Change Control""",
    'description': """An ISO Quality Management System (QMS) Documentation and Change Control Addon for Odoo""",
    'author': "Hayden McCarthy",
    'website': "http://www.haydenmccarthy.info",

    'category': 'Tools',
    'version': '0.1',

    'depends': ['base', 'mail', 'hr'],
    'data': [
        'security/ir.model.access.csv',
        
        #DATA
        'data/iso_qms_document_stage_data.xml',
        'data/iso_qms_change_control_stage_data.xml',
        
        #VIEWS
        'views/iso_qms_document_views.xml',
        'views/iso_qms_document_stage_views.xml',
        'views/iso_qms_change_control_views.xml',
        'views/iso_qms_change_control_stage_views.xml',
        #'views/iso_qms_training_views.xml',
        #'views/iso_qms_training_stage_views.xml',
        'views/menus.xml',
    ],
}

