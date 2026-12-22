from odoo import fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    # Custom code received from the sale order line
    custom_code = fields.Char(string="Code")
