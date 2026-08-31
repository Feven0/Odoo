# -*- coding: utf-8 -*-
from odoo import api, fields, models

PARAM_AMOUNT = "construction_management.quotation_approval_threshold"
PARAM_DISCOUNT = "construction_management.quotation_discount_threshold"
PARAM_REQUISITION = "construction_management.requisition_manager_threshold"


class ConstructionConfigSettings(models.TransientModel):
    _name = "construction.config.settings"
    _description = "Construction Settings"

    quotation_amount_threshold = fields.Float(
        string="Quotation Approval Threshold",
        help="Quotations whose total exceeds this amount require Construction "
             "Manager approval before confirmation.",
    )
    quotation_discount_threshold = fields.Float(
        string="Quotation Discount Threshold (%)",
        help="Quotations with a line discount above this percentage require "
             "Construction Manager approval.",
    )
    requisition_manager_threshold = fields.Float(
        string="Requisition Manager Threshold",
        help="Material requisitions above this value (or over the project "
             "material budget) are escalated to Construction Manager approval.",
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        icp = self.env["ir.config_parameter"].sudo()
        res.update(
            quotation_amount_threshold=float(icp.get_param(PARAM_AMOUNT, 0.0)),
            quotation_discount_threshold=float(icp.get_param(PARAM_DISCOUNT, 0.0)),
            requisition_manager_threshold=float(icp.get_param(PARAM_REQUISITION, 0.0)),
        )
        return res

    def action_apply(self):
        self.ensure_one()
        icp = self.env["ir.config_parameter"].sudo()
        icp.set_param(PARAM_AMOUNT, self.quotation_amount_threshold)
        icp.set_param(PARAM_DISCOUNT, self.quotation_discount_threshold)
        icp.set_param(PARAM_REQUISITION, self.requisition_manager_threshold)
        return {"type": "ir.actions.act_window_close"}
