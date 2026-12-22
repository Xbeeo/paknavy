from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    # Checkbox: when ticked, POS asks for a custom code
    is_code = fields.Boolean(string="Is Code")

    @api.model
    def _load_pos_data_fields(self, config):
        # Send is_code to the POS along with the standard fields
        return super()._load_pos_data_fields(config) + ['is_code']
