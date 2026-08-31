# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError

PARAM_AMOUNT = "construction_management.quotation_approval_threshold"
PARAM_DISCOUNT = "construction_management.quotation_discount_threshold"
GROUP_MANAGER = "construction_management.group_construction_manager"


class SaleOrder(models.Model):
    _inherit = "sale.order"

    approval_state = fields.Selection(
        selection=[
            ("none", "No Approval Needed"),
            ("to_approve", "To Approve"),
            ("approved", "Approved"),
        ],
        string="Approval Status",
        default="none",
        copy=False,
        tracking=True,
    )
    needs_approval = fields.Boolean(
        string="Needs Approval",
        compute="_compute_needs_approval",
        store=True,
    )
    approval_reason = fields.Char(
        string="Approval Reason",
        compute="_compute_needs_approval",
        store=True,
    )
    max_line_discount = fields.Float(
        string="Max Line Discount (%)",
        compute="_compute_needs_approval",
        store=True,
    )
    approval_threshold = fields.Monetary(
        string="Approval Threshold",
        compute="_compute_thresholds",
        currency_field="currency_id",
    )
    discount_threshold = fields.Float(
        string="Discount Threshold (%)",
        compute="_compute_thresholds",
    )
    approved_by = fields.Many2one(
        comodel_name="res.users",
        string="Approved By",
        readonly=True,
        copy=False,
    )
    approved_on = fields.Datetime(string="Approved On", readonly=True, copy=False)

    # ------------------------------------------------------------------
    def _get_thresholds(self):
        icp = self.env["ir.config_parameter"].sudo()
        return (
            float(icp.get_param(PARAM_AMOUNT, 0.0)),
            float(icp.get_param(PARAM_DISCOUNT, 0.0)),
        )

    def _compute_thresholds(self):
        amount, discount = self._get_thresholds()
        for order in self:
            order.approval_threshold = amount
            order.discount_threshold = discount

    @api.depends("amount_total", "order_line.discount")
    def _compute_needs_approval(self):
        amount_threshold, discount_threshold = self._get_thresholds()
        for order in self:
            max_discount = max(order.order_line.mapped("discount") or [0.0])
            reasons = []
            if amount_threshold and order.amount_total > amount_threshold:
                reasons.append("amount above threshold")
            if discount_threshold and max_discount > discount_threshold:
                reasons.append("discount above %.0f%%" % discount_threshold)
            order.max_line_discount = max_discount
            order.needs_approval = bool(reasons)
            order.approval_reason = ", ".join(reasons)

    # ------------------------------------------------------------------
    def action_request_approval(self):
        for order in self:
            if not order.needs_approval:
                order.approval_state = "approved"
            else:
                order.approval_state = "to_approve"
                manager_group = self.env.ref(GROUP_MANAGER, raise_if_not_found=False)
                manager = manager_group.users[:1] if manager_group else False
                if manager:
                    order.activity_schedule(
                        "mail.mail_activity_data_todo",
                        user_id=manager.id,
                        summary="Quotation %s needs approval (%s)."
                        % (order.name, order.approval_reason),
                    )
        return True

    def action_approve_quotation(self):
        if not self.env.user.has_group(GROUP_MANAGER):
            raise UserError(
                "Only a Construction Manager can approve high-value quotations."
            )
        self.activity_ids.unlink()
        self.write(
            {
                "approval_state": "approved",
                "approved_by": self.env.user.id,
                "approved_on": fields.Datetime.now(),
            }
        )
        return True

    def action_confirm(self):
        for order in self:
            if order.needs_approval and order.approval_state != "approved":
                raise UserError(
                    "This quotation requires manager approval (%s) before "
                    "confirmation." % (order.approval_reason or "policy")
                )
        return super().action_confirm()
