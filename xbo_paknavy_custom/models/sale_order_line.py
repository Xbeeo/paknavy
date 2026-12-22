from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    # Taken from the selected product, used by the view conditions
    is_code = fields.Boolean(related='product_id.product_tmpl_id.is_code')
    # Code entered by the user on the order line
    custom_code = fields.Char(string="Code")

    @api.onchange('product_id')
    def _onchange_product_id_custom_code(self):
        # Clear the old code when the new product does not need one
        if not self.product_id.product_tmpl_id.is_code:
            self.custom_code = False
        else:
            # A coded product is always one unit per line
            self.product_uom_qty = 1

    @api.constrains('product_id', 'product_uom_qty', 'custom_code')
    def _check_custom_code_line(self):
        for line in self.filtered('is_code'):
            # Block any quantity other than 1
            if line.product_uom_qty != 1:
                raise ValidationError(_(
                    "Quantity of '%s' must be 1. Add a new line for each unit.",
                    line.product_id.display_name,
                ))
            # Find another line in this order with the same product and code
            duplicate = line.order_id.order_line.filtered(
                lambda other: other != line
                and other.product_id == line.product_id
                and other.custom_code
                and other.custom_code == line.custom_code
            )
            if duplicate:
                raise ValidationError(_(
                    "Custom code '%s' is already used for this product.",
                    line.custom_code,
                ))

    def _prepare_invoice_line(self, **optional_values):
        # Get the standard invoice line values from Odoo
        values = super()._prepare_invoice_line(**optional_values)
        # Copy the custom code to the invoice line
        values['custom_code'] = self.custom_code
        return values