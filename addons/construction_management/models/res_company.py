# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    company_name_am = fields.Char(string="Company Name (Amharic)")
    stamp = fields.Binary(string="Company Stamp")
