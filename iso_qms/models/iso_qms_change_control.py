from odoo import models, fields, api, exceptions

class IsoQmsChangeControl(models.Model):
    _name = 'iso.qms.change.control'
    _description = 'QMS Change Control'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'sequence'

    active = fields.Boolean(
        string='Active',
        default=True,
    )
    sequence = fields.Integer(
        string='Sequence',
    )
    name = fields.Char(
        string='Name',
        copy=False,
    )
    stage_id = fields.Many2one(
        string='Stage',
        comodel_name='iso.qms.change.control.stage',
        default=lambda self: self.env['iso.qms.change.control.stage'].search([], limit=1),
        tracking=True,
        copy=False,
        group_expand='_read_group_stage_ids',
    )
    activity_user_id = fields.Many2one(
        string='Activity User',
        comodel_name='res.users',
        default=lambda self: self.env.user,
    )
    user_id = fields.Many2one(
        string='Responsible User',
        comodel_name='res.users',
        required=True,
    )
    #
    #
    #
    document_type = fields.Selection(
        string='Document Type',
        selection=[
            ('Process', 'Process'), 
            ('Procedure', 'Procedure'),
            ('Work Instruction', 'Work Instruction'),
            ('Policy', 'Policy'),
            ('Form', 'Form')
        ],
        tracking=True,
        copy=False
    )
    approval_date = fields.Date(
        string='Approval Date',
        tracking=True,
        copy=False,
    )
    #
    #
    #
    previous_revision = fields.Many2one(
        string="Previous Revision",
        comodel_name='iso.qms.document',
        copy=False,
        help='The document being revised',
    )
    revision_after_change = fields.Many2one(
        string="Revision After Change",
        comodel_name='iso.qms.document',
        copy=False,
        help='The new document created by the revision',
    )
    change_created_by_id = fields.Many2one(
        'res.users',
        string="Created by",
        default=lambda self: self.env.user,
    )
    requestor_department_id = fields.Many2one(
        'hr.department',
        string="Requestor Department",
    )
    affected_department_ids = fields.Many2many(
        'hr.department',
        string="Affected Departments",
    )
    approval = fields.Boolean(
        string="Approval",
    )
    description_of_change = fields.Text(
        string="Description of Change",
    )
    reason_for_change = fields.Text(
        string="Reason for Change",
    )
    draft_document_file = fields.Binary(
        string='Document',
        attachment=True,
        copy=False,
    )

    @api.model
    def create(self, vals):
        templates = super(IsoQmsChangeControl, self).create(vals)
        seq = self.env['ir.sequence'].get('iso.qms.change.control')
        templates.name = seq
        
        return templates

    def write(self, vals):
        stage_changed = 'stage_id' in vals
        previous_stages = {}
        if stage_changed:
            previous_stages = {control.id: control.stage_id.id for control in self}

        res = super(IsoQmsChangeControl, self).write(vals)

        if stage_changed:
            for control in self:
                if previous_stages.get(control.id) != control.stage_id.id:
                    control._handle_stage_transition()
        return res

    def _handle_stage_transition(self):
        """Synchronize linked documents and log chatter when the stage changes."""
        Document = self.env['iso.qms.document']
        linked_doc = Document.search([('change_control', '=', self.id)], limit=1)
        if not linked_doc:
            return

        stage_name = self.stage_id.display_name or self.stage_id.name or 'Unknown'
        stage_message = (
            f"Change control <b>{self.display_name}</b> moved to stage "
            f"<b>{stage_name}</b>."
        )
        linked_doc.message_post(body=stage_message)

        previous_doc = Document.search([('superseded_by', '=', linked_doc.id)], limit=1)
        if previous_doc:
            previous_doc.message_post(body=stage_message)

        approved_stage = self.env.ref('iso_qms.iso_qms_change_control_stage_approved', raise_if_not_found=False)
        if not approved_stage or self.stage_id.id != approved_stage.id:
            return

        document_stage_approved = self.env.ref('iso_qms.iso_qms_document_stage_approved', raise_if_not_found=False)
        document_stage_superseded = self.env.ref('iso_qms.iso_qms_document_stage_superseded', raise_if_not_found=False)

        if document_stage_approved and linked_doc.stage_id.id != document_stage_approved.id:
            linked_doc.write({'stage_id': document_stage_approved.id})
            linked_doc.message_post(
                body=(
                    f"Document automatically moved to stage <b>{document_stage_approved.display_name}</b> "
                    f"after change control <b>{self.display_name}</b> approval."
                )
            )

        if previous_doc and document_stage_superseded and previous_doc.stage_id.id != document_stage_superseded.id:
            previous_doc.write({'stage_id': document_stage_superseded.id})
            previous_doc.message_post(
                body=(
                    f"Document moved to stage <b>{document_stage_superseded.display_name}</b> "
                    f"after change control <b>{self.display_name}</b> approval."
                )
            )

    @api.model
    def _read_group_stage_ids(self, stages, domain, order):
        """Show all stages as columns in kanban, even if empty."""
        return self.env['iso.qms.change.control.stage'].search([], order=order)