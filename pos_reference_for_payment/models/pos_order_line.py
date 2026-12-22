from odoo import api, fields, models


class PosOrderLine(models.Model):
    _inherit = 'pos.order.line'

    # Stores the code typed by the cashier
    custom_code = fields.Char(string="Code")

    @api.model
    def _load_pos_data_fields(self, config):
        # Make custom_code available on POS order lines
        return super()._load_pos_data_fields(config) + ['custom_code']
