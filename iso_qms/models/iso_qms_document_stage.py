from odoo import models, fields, api, exceptions

class IsoQmsDocumentStage(models.Model):
    _name = 'iso.qms.document.stage'
    _description = 'QMS Document Stage'
    _order = 'sequence'

    sequence = fields.Integer(
        string='Sequence',
    )
    name = fields.Char(
        string='Name',
        copy=True
    )
    