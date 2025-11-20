from odoo import models, fields, api, exceptions

class IsoQmsChangeControlStage(models.Model):
    _name = 'iso.qms.change.control.stage'
    _description = 'QMS Change Control Stage'
    _order = 'sequence'

    sequence = fields.Integer(
        string='Sequence',
    )
    name = fields.Char(
        string='Name',
        copy=True
    )
    