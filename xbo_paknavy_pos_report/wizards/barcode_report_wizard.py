# -*- coding: utf-8 -*-
import base64
import io
from datetime import datetime, time

import pytz
import xlsxwriter

from odoo import fields, models, _
from odoo.exceptions import ValidationError


def _local_to_utc(env, value):
    # Convert a naive datetime in the user's timezone to naive UTC
    tz = pytz.timezone(env.user.tz or "UTC")
    return tz.localize(value).astimezone(pytz.utc).replace(tzinfo=None)


def _today_at(env, clock):
    # Today's date (user's timezone) combined with the given time, in UTC
    today = datetime.now(pytz.timezone(env.user.tz or "UTC")).date()
    return _local_to_utc(env, datetime.combine(today, clock))


class BarcodeReportWizard(models.TransientModel):
    _name = "barcode.report.wizard"
    _description = "Barcode Report Wizard"

    date_from = fields.Datetime(string="Date From", required=True,
                                default=lambda self: _today_at(self.env, time.min))
    date_to = fields.Datetime(string="Date To", required=True,
                              default=lambda self: _today_at(self.env, time(23, 59, 59)))
    pos_config_ids = fields.Many2many("pos.config", string="Point of Sale")
    # Generated Excel file, stored so the user can download it
    file_data = fields.Binary(string="File", readonly=True)
    # Name of the downloaded file
    file_name = fields.Char(string="File Name")

    def action_print(self):
        self.ensure_one()

        if self.date_from > self.date_to:
            raise ValidationError(_("Date From cannot be greater than Date To."))

        # Step 1: find the POS orders in the selected datetime range
        order_domain = [
            ("date_order", ">=", self.date_from),
            ("date_order", "<=", self.date_to),
            ("state", "in", ["paid", "done"]),
        ]
        if self.pos_config_ids:
            order_domain.append(("config_id", "in", self.pos_config_ids.ids))
        orders = self.env["pos.order"].search(order_domain, order="date_order asc")

        # Step 2: keep only the lines that have a custom code
        data = []
        for order in orders:
            lines = order.lines.filtered(lambda l: l.custom_code)
            if lines:
                data.append((order, lines))

        # Step 3: create the Excel file in memory
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {"in_memory": True})
        sheet = workbook.add_worksheet("Barcode Report")

        navy = "#1F3864"
        title_fmt = workbook.add_format({"bold": True, "font_size": 20, "font_color": "white",
                                         "bg_color": navy, "align": "center", "valign": "vcenter"})
        label_fmt = workbook.add_format({"bold": True})
        head_fmt = workbook.add_format({"bold": True, "font_color": "white", "bg_color": navy,
                                        "align": "center", "valign": "vcenter", "border": 1})
        cell_fmt = workbook.add_format({"align": "center", "valign": "vcenter", "border": 1})
        left_fmt = workbook.add_format({"align": "left", "valign": "vcenter", "border": 1})
        money_fmt = workbook.add_format({"align": "center", "valign": "vcenter", "border": 1,
                                         "num_format": "#,##0.00"})
        tot_lbl_fmt = workbook.add_format({"bold": True, "align": "right", "bg_color": "#F0F0F0",
                                           "border": 1, "font_color": navy})
        tot_val_fmt = workbook.add_format({"bold": True, "align": "center", "bg_color": "#F0F0F0",
                                           "border": 1, "num_format": "#,##0.00"})

        # Column widths: Sr, Date, Name, Job Position, Product, Barcode, Qty, Unit Price, Total Price
        for col, width in enumerate([8, 20, 24, 22, 30, 18, 8, 14, 14]):
            sheet.set_column(col, col, width)

        sheet.merge_range(0, 0, 0, 8, "BARCODE REPORT", title_fmt)
        sheet.set_row(0, 35)

        # Selected filters, shown in the user's timezone
        date_from_local = fields.Datetime.context_timestamp(self, self.date_from)
        date_to_local = fields.Datetime.context_timestamp(self, self.date_to)
        pos_names = ", ".join(self.pos_config_ids.mapped("name")) or "All POS"
        sheet.write(2, 0, "Date From:", label_fmt)
        sheet.write(2, 1, date_from_local.strftime("%d-%b-%Y %H:%M"))
        sheet.write(3, 0, "Date To:", label_fmt)
        sheet.write(3, 1, date_to_local.strftime("%d-%b-%Y %H:%M"))
        sheet.write(4, 0, "POS:", label_fmt)
        sheet.write(4, 1, pos_names)

        # Table header
        row = 6
        headers = ["Sr No", "Date", "Name", "Job Position", "Product", "Barcode", "Qty", "Unit Price", "Total Price"]
        for col, header in enumerate(headers):
            sheet.write(row, col, header, head_fmt)
        row += 1

        total_qty = 0.0
        total_price = 0.0

        # Data rows
        for sr, (order, lines) in enumerate(data, start=1):
            first = row
            last = row + len(lines) - 1
            order_date = fields.Datetime.context_timestamp(
                self, order.date_order).strftime("%d-%b-%Y %H:%M")
            customer = order.partner_id.name or ""

            # Find the employee linked to this customer, if any
            employee = self.env["hr.employee"]
            if order.partner_id:
                employee = employee.sudo().search([
                    "|",
                    ("work_contact_id", "=", order.partner_id.id),
                    ("user_id.partner_id", "=", order.partner_id.id),
                ], limit=1)
            job_position = employee.job_id.name or ""

            # Merge Sr No, Date, Name and Job Position when the order has several lines
            for col, value in enumerate([sr, order_date, customer, job_position]):
                if last > first:
                    sheet.merge_range(first, col, last, col, value, cell_fmt)
                else:
                    sheet.write(first, col, value, cell_fmt)

            for line in lines:
                line_total = line.price_subtotal_incl  # tax included
                sheet.write(row, 4, line.product_id.display_name, left_fmt)
                sheet.write(row, 5, line.custom_code, cell_fmt)
                sheet.write(row, 6, line.qty, cell_fmt)
                sheet.write(row, 7, line.price_unit, money_fmt)
                sheet.write(row, 8, line_total, money_fmt)
                total_qty += line.qty
                total_price += line_total
                row += 1

        # Totals
        row += 1
        sheet.write(row, 7, "Total Qty", tot_lbl_fmt)
        sheet.write(row, 8, total_qty, tot_val_fmt)
        sheet.write(row + 1, 7, "Total Price", tot_lbl_fmt)
        sheet.write(row + 1, 8, total_price, tot_val_fmt)

        workbook.close()

        # Step 4: save the file on the wizard and download it
        self.write({
            "file_data": base64.b64encode(output.getvalue()),
            "file_name": "Barcode_Report_%s_to_%s.xlsx" % (
                date_from_local.strftime("%Y%m%d_%H%M"),
                date_to_local.strftime("%Y%m%d_%H%M")),
        })
        return {
            "type": "ir.actions.act_url",
            "url": "/web/content/?model=%s&id=%s&field=file_data&filename_field=file_name&download=true"
                   % (self._name, self.id),
            "target": "self",
        }