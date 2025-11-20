from odoo import models, fields, api, exceptions

class IsoQmsDocument(models.Model):
    _name = 'iso.qms.document'
    _description = 'QMS Document'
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
        comodel_name='iso.qms.document.stage',
        default=lambda self: self.env['iso.qms.document.stage'].search([], limit=1),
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
    document_type = fields.Selection(
        string='Document Type',
        selection=[
            ('Process', 'Process'), 
            ('Procedure', 'Procedure'),
            ('Work Instruction', 'Work Instruction'),
            ('Policy', 'Policy'),
            ('Form', 'Form')
        ],
        required=True,
        tracking=True,
        copy=False
    )
    approval_date = fields.Date(
        string='Approval Date',
        tracking=True,
        copy=False,
    )
    revision_level = fields.Char(
        string='Revision Level',
        tracking=True,
        copy=False,
    )
    relevant_departments = fields.Many2many(
        string='Relevant Departments',
        comodel_name='hr.department',
        copy=True,
    )
    document_file = fields.Binary(
        string='Document',
        attachment=True,
        copy=False,
    )
    change_control = fields.Many2one(
        string='Change Control',
        comodel_name='iso.qms.change.control',
        copy=False,
        help='The change control record that initiated this revision.',
    )
    superseded_by = fields.Many2one(
        string='Superseded By',
        comodel_name='iso.qms.document',
        copy=False,
        help='The document that supersedes this one',
    )

    @api.model
    def _get_base_name(self, name):
        """Extract base name from document name (e.g., 'PS001' from 'PS001-A')."""
        if not name:
            return None
        # Split by '-' and take the first part
        parts = name.split('-')
        return parts[0] if parts else name

    @api.model
    def _get_next_revision_level(self, base_name):
        """Get the next revision level for a base name (A, B, C, ..., Z, AA, BB, etc.)."""
        # Find all documents with this base name (must start with base_name followed by '-')
        # This ensures we only get documents like "PS001-A", not "PS0010-A"
        existing_docs = self.search([
            ('name', 'like', base_name + '-%')
        ])
        
        revision_levels = []
        for doc in existing_docs:
            if doc.name and doc.name.startswith(base_name + '-'):
                rev_part = doc.name.split('-', 1)[1]
                # Only consider if it's a valid revision level (alpha only)
                if rev_part and rev_part.isalpha():
                    revision_levels.append(rev_part.upper())
        
        if not revision_levels:
            return 'A'
        
        # Sort revision levels properly: single letters first (A-Z), then double letters (AA-ZZ)
        # Custom sort: single letters come before double letters of the same first character
        def sort_key(rev):
            if len(rev) == 1:
                # Single letters: use ord value, but ensure they come before double letters
                return (0, ord(rev))
            else:
                # Double letters: use ord value with offset
                return (1, ord(rev[0]))
        
        revision_levels.sort(key=sort_key)
        last_rev = revision_levels[-1]
        
        # Generate next revision level
        if len(last_rev) == 1:
            # Single letter: A-Z
            if last_rev < 'Z':
                return chr(ord(last_rev) + 1)
            else:
                # After Z, go to AA
                return 'AA'
        else:
            # Double letter: AA, BB, CC, etc.
            # Check if it's a repeated letter pattern (AA, BB, CC)
            if len(last_rev) == 2 and last_rev[0] == last_rev[1]:
                first_char = last_rev[0]
                if first_char < 'Z':
                    # Increment: AA -> BB, BB -> CC, etc.
                    next_char = chr(ord(first_char) + 1)
                    return next_char + next_char
                else:
                    # After ZZ, go to AAA
                    return 'AAA'
            else:
                # If it's not a repeated pattern, convert to next repeated pattern
                # For example, if we have AB, we want to go to BB
                first_char = last_rev[0]
                if first_char < 'Z':
                    next_char = chr(ord(first_char) + 1)
                    return next_char + next_char
                else:
                    return 'AAA'
    
    @api.model
    def _generate_document_name(self, doc_type):
        """Generate a new document name with revision level."""
        # Map document types to sequence codes
        sequence_map = {
            'Process': 'iso.qms.document.process',
            'Procedure': 'iso.qms.document.procedure',
            'Work Instruction': 'iso.qms.document.work_instruction',
            'Policy': 'iso.qms.document.policy',
            'Form': 'iso.qms.document.form',
        }
        
        # Get the appropriate sequence code
        sequence_code = sequence_map.get(doc_type)
        if not sequence_code:
            raise exceptions.ValidationError(f'Invalid document type: {doc_type}')
        
        # Generate base sequence number
        base_seq = self.env['ir.sequence'].next_by_code(sequence_code)
        if not base_seq:
            raise exceptions.ValidationError(f'Sequence not found for document type: {doc_type}')
        
        # Get next revision level for this base name
        revision_level = self._get_next_revision_level(base_seq)
        
        # Format: PS001-A, PS001-B, etc.
        return f"{base_seq}-{revision_level}"

    @api.model
    def create(self, vals):
        # Only generate sequence if name is not already provided (for revisions)
        if not vals.get('name'):
            # Get document type from vals
            doc_type = vals.get('document_type')
            if not doc_type:
                raise exceptions.ValidationError('Document Type is required.')
            
            # Generate document name with revision level
            vals['name'] = self._generate_document_name(doc_type)
        
        return super(IsoQmsDocument, self).create(vals)

    def action_document_revision(self):
        """Create a new revision of the document with the next revision level."""
        self.ensure_one()
        
        # Get the base name (e.g., 'PS001' from 'PS001-A')
        base_name = self._get_base_name(self.name)
        if not base_name:
            raise exceptions.ValidationError('Cannot create revision: document name is invalid.')
        
        # Get the next revision level
        next_revision_level = self._get_next_revision_level(base_name)
        
        # Generate new name with next revision level
        new_name = f"{base_name}-{next_revision_level}"
        
        # Get the first stage (Draft) for the new revision
        draft_stage = self.env['iso.qms.document.stage'].search([], limit=1, order='sequence')
        
        # Prepare values for the new revision
        # Copy: document_type, relevant_departments, document_file, user_id
        # Reset: stage_id (to Draft), approval_date (clear), revision_level (set to new level)
        vals = {
            'name': new_name,  # New name with next revision level
            'document_type': self.document_type,  # Same type
            'relevant_departments': [(6, 0, self.relevant_departments.ids)],  # Copy many2many
            'document_file': self.document_file,  # Copy file
            'user_id': self.user_id.id,  # Same responsible user
            'stage_id': draft_stage.id if draft_stage else False,  # Reset to Draft
            'approval_date': False,  # Clear approval date
            'revision_level': next_revision_level,  # Set to new revision level
        }
        
        # Create the new revision
        new_revision = self.create(vals)

        # Create a change control record for this revision
        change_control_vals = {
            'user_id': self.user_id.id,
            'document_type': self.document_type,
            'previous_revision': self.id,
            'revision_after_change': new_revision.id,
        }
        change_control = self.env['iso.qms.change.control'].create(change_control_vals)

        # Link the new revision to the change control
        new_revision.write({'change_control': change_control.id})
        
        # Set superseded_by on the original document (stage change handled once change control is approved)
        self.write({'superseded_by': new_revision.id})

        # Log chatter messages for both documents referencing the change control
        change_control_message = (
            f"Change control <b>{change_control.display_name}</b> created to manage revision "
            f"from <b>{self.display_name}</b> (revision {self.revision_level or 'N/A'}) "
            f"to <b>{new_revision.display_name}</b> (revision {next_revision_level})."
        )
        self.message_post(body=change_control_message)
        new_revision.message_post(body=change_control_message)
        
        # Return action to open the new revision
        return {
            'type': 'ir.actions.act_window',
            'name': 'Document Revision',
            'res_model': 'iso.qms.document',
            'res_id': new_revision.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def _read_group_stage_ids(self, stages, domain, order):
        """Show all stages as columns in kanban, even if empty."""
        return self.env['iso.qms.document.stage'].search([], order=order)