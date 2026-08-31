# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

# Security group external identifiers used for stage gating & routing.
GROUP_ENGINEER = "construction_management.group_construction_site_engineer"
GROUP_PM = "construction_management.group_construction_project_manager"
GROUP_PROCUREMENT = "construction_management.group_construction_procurement"
GROUP_MANAGER = "construction_management.group_construction_manager"

PARAM_MANAGER_THRESHOLD = "construction_management.requisition_manager_threshold"


class MaterialRequisition(models.Model):
    _name = "construction.material.requisition"
    _description = "Construction Material Requisition"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "priority desc, date_request desc, id desc"
    _check_company_auto = True

    name = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        default="/",
        index=True,
    )
    project_id = fields.Many2one(
        comodel_name="project.project",
        string="Project",
        required=True,
        check_company=True,
        tracking=True,
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        related="company_id.currency_id",
        string="Currency",
        readonly=True,
    )
    analytic_account_id = fields.Many2one(
        comodel_name="account.analytic.account",
        related="project_id.account_id",
        string="Analytic Account",
        store=True,
        readonly=True,
    )
    requested_by = fields.Many2one(
        comodel_name="res.users",
        string="Requested By",
        default=lambda self: self.env.user,
        required=True,
        tracking=True,
    )
    date_request = fields.Date(
        string="Request Date",
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )
    required_date = fields.Date(string="Required Date", tracking=True)
    priority = fields.Selection(
        selection=[
            ("0", "Normal"),
            ("1", "Urgent"),
        ],
        string="Priority",
        default="0",
        tracking=True,
    )
    urgency_reason = fields.Char(string="Urgency Justification")
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("to_pm", "PM Approval"),
            ("to_procurement", "Procurement"),
            ("to_manager", "Manager Approval"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="draft",
        tracking=True,
        copy=False,
        index=True,
    )
    line_ids = fields.One2many(
        comodel_name="construction.material.requisition.line",
        inverse_name="requisition_id",
        string="Requisition Lines",
        copy=True,
    )
    notes = fields.Text(string="Notes")

    pm_approver_id = fields.Many2one("res.users", string="PM Approver", readonly=True, copy=False)
    pm_approved_on = fields.Datetime(string="PM Approved On", readonly=True, copy=False)
    procurement_approver_id = fields.Many2one("res.users", string="Procurement Approver", readonly=True, copy=False)
    procurement_approved_on = fields.Datetime(string="Procurement Approved On", readonly=True, copy=False)
    manager_approver_id = fields.Many2one("res.users", string="Manager Approver", readonly=True, copy=False)
    manager_approved_on = fields.Datetime(string="Manager Approved On", readonly=True, copy=False)
    reject_reason = fields.Text(string="Rejection Reason", copy=False, tracking=True)

    estimated_total = fields.Monetary(
        string="Estimated Total",
        compute="_compute_estimated_total",
        currency_field="currency_id",
        store=True,
        tracking=True,
    )
    days_to_approve = fields.Float(
        string="Approval Lead Time (days)",
        compute="_compute_days_to_approve",
        store=True,
        aggregator="avg",
        help="Calendar days from request date to final approval.",
    )
    budget_remaining = fields.Monetary(
        related="project_id.budget_remaining",
        string="Project Budget Remaining",
        readonly=True,
    )
    is_over_budget = fields.Boolean(
        string="Over Budget",
        compute="_compute_approval_routing",
    )
    requires_manager = fields.Boolean(
        string="Needs Manager Approval",
        compute="_compute_approval_routing",
        help="True when the requisition is over budget or exceeds the "
             "manager approval threshold.",
    )

    purchase_order_ids = fields.Many2many(
        comodel_name="purchase.order",
        relation="construction_requisition_purchase_rel",
        column1="requisition_id",
        column2="purchase_order_id",
        string="Purchase Orders",
        copy=False,
    )
    purchase_order_count = fields.Integer(
        string="RFQ Count",
        compute="_compute_purchase_order_count",
    )
    manufacturing_order_ids = fields.Many2many(
        comodel_name="mrp.production",
        relation="construction_requisition_mo_rel",
        column1="requisition_id",
        column2="production_id",
        string="Manufacturing Orders",
        copy=False,
    )
    manufacturing_order_count = fields.Integer(
        string="MO Count",
        compute="_compute_purchase_order_count",
    )

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    @api.depends("line_ids.price_subtotal")
    def _compute_estimated_total(self):
        for req in self:
            req.estimated_total = sum(req.line_ids.mapped("price_subtotal"))

    @api.depends(
        "state",
        "date_request",
        "pm_approved_on",
        "procurement_approved_on",
        "manager_approved_on",
    )
    def _compute_days_to_approve(self):
        for req in self:
            approvals = [
                dt for dt in (
                    req.pm_approved_on,
                    req.procurement_approved_on,
                    req.manager_approved_on,
                ) if dt
            ]
            if req.state == "approved" and req.date_request and approvals:
                final_approval = max(approvals)
                start = fields.Datetime.to_datetime(req.date_request)
                req.days_to_approve = (final_approval - start).total_seconds() / 86400.0
            else:
                req.days_to_approve = 0.0

    def _compute_approval_routing(self):
        threshold = self._manager_threshold()
        for req in self:
            budget = req.project_id.material_budget
            over = bool(budget) and req.estimated_total > req.project_id.budget_remaining
            req.is_over_budget = over
            req.requires_manager = over or (
                bool(threshold) and req.estimated_total > threshold
            )

    @api.depends("purchase_order_ids", "manufacturing_order_ids")
    def _compute_purchase_order_count(self):
        for req in self:
            req.purchase_order_count = len(req.purchase_order_ids)
            req.manufacturing_order_count = len(req.manufacturing_order_ids)

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------
    @api.constrains("date_request", "required_date")
    def _check_dates(self):
        for req in self:
            if req.required_date and req.required_date < req.date_request:
                raise ValidationError(
                    "The required date cannot be earlier than the request date."
                )

    @api.constrains("priority", "urgency_reason")
    def _check_urgency(self):
        for req in self:
            if req.priority == "1" and not (req.urgency_reason or "").strip():
                raise ValidationError(
                    "Urgent requisitions require an urgency justification."
                )

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") == "/":
                company_id = vals.get("company_id", self.env.company.id)
                vals["name"] = self.env["ir.sequence"].with_company(
                    company_id
                ).next_by_code("construction.material.requisition") or "/"
        return super().create(vals_list)

    def write(self, vals):
        # Lines are frozen once the requisition leaves draft.
        if "line_ids" in vals:
            for req in self:
                if req.state != "draft":
                    raise UserError(
                        "Material lines can only be edited while the "
                        "requisition is in Draft."
                    )
        return super().write(vals)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @api.model
    def _manager_threshold(self):
        return float(
            self.env["ir.config_parameter"].sudo().get_param(
                PARAM_MANAGER_THRESHOLD, 0.0
            )
        )

    def _ensure_group(self, group_xmlid, action_label):
        if not self.env.user.has_group(group_xmlid):
            raise UserError(
                "You are not allowed to %s. Required role is missing." % action_label
            )

    def _validate_ready_for_submission(self):
        for req in self:
            if not req.line_ids:
                raise UserError(
                    "You cannot submit a requisition without any material lines."
                )
            for line in req.line_ids:
                if line.product_qty <= 0:
                    raise UserError(
                        "Quantity must be positive for product '%s'."
                        % line.product_id.display_name
                    )
                if not line.product_uom_id:
                    raise UserError(
                        "Unit of measure is required for product '%s'."
                        % line.product_id.display_name
                    )
            engineer = req.requested_by
            allowed = (
                engineer == self.env.user
                or self.env.user in req.project_id.site_engineer_ids
                or self.env.user.has_group(GROUP_PM)
            )
            if not allowed:
                raise UserError(
                    "Only the requester, an assigned site engineer, or a "
                    "project manager can submit this requisition."
                )

    def _stage_responsible(self, group_xmlid):
        """Pick a user to receive the next-stage activity."""
        self.ensure_one()
        if group_xmlid == GROUP_PM and self.project_id.user_id:
            return self.project_id.user_id
        group = self.env.ref(group_xmlid, raise_if_not_found=False)
        if group and group.users:
            return group.users[0]
        return self.env.user

    def _notify_next_stage(self, group_xmlid, summary, template_xmlid=None):
        self.ensure_one()
        responsible = self._stage_responsible(group_xmlid)
        if responsible:
            self.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=responsible.id,
                summary=summary,
                note=summary,
            )
        if template_xmlid:
            template = self.env.ref(template_xmlid, raise_if_not_found=False)
            if template:
                template.send_mail(self.id, force_send=False)

    def _clear_activities(self):
        self.activity_ids.unlink()

    # ------------------------------------------------------------------
    # Workflow transitions
    # ------------------------------------------------------------------
    def action_submit(self):
        for req in self:
            if req.state != "draft":
                raise UserError("Only draft requisitions can be submitted.")
        self._validate_ready_for_submission()
        self.write({"state": "to_pm", "reject_reason": False})
        for req in self:
            req.message_subscribe(partner_ids=req.requested_by.partner_id.ids)
            req._notify_next_stage(
                GROUP_PM,
                "Requisition %s awaits your PM approval." % req.name,
                "construction_management.mail_template_requisition_submitted",
            )
        return True

    def action_approve_pm(self):
        self._ensure_group(GROUP_PM, "approve at the Project Manager stage")
        for req in self:
            if req.state != "to_pm":
                raise UserError("This requisition is not awaiting PM approval.")
        self._clear_activities()
        self.write(
            {
                "state": "to_procurement",
                "pm_approver_id": self.env.user.id,
                "pm_approved_on": fields.Datetime.now(),
            }
        )
        for req in self:
            req.message_post(body="Approved by Project Manager %s." % self.env.user.name)
            req._notify_next_stage(
                GROUP_PROCUREMENT,
                "Requisition %s awaits procurement review." % req.name,
            )
        return True

    def action_approve_procurement(self):
        self._ensure_group(GROUP_PROCUREMENT, "approve at the Procurement stage")
        for req in self:
            if req.state != "to_procurement":
                raise UserError("This requisition is not awaiting procurement approval.")
        self._clear_activities()
        for req in self:
            req.write(
                {
                    "procurement_approver_id": self.env.user.id,
                    "procurement_approved_on": fields.Datetime.now(),
                }
            )
            if req.requires_manager:
                req.state = "to_manager"
                reason = "over budget" if req.is_over_budget else "above the approval threshold"
                req.message_post(
                    body="Escalated to Construction Manager (%s)." % reason
                )
                req._notify_next_stage(
                    GROUP_MANAGER,
                    "Requisition %s requires manager approval (%s)." % (req.name, reason),
                )
            else:
                req._approve_and_procure()
        return True

    def action_approve_manager(self):
        self._ensure_group(GROUP_MANAGER, "give final manager approval")
        for req in self:
            if req.state != "to_manager":
                raise UserError("This requisition is not awaiting manager approval.")
        self._clear_activities()
        for req in self:
            req.write(
                {
                    "manager_approver_id": self.env.user.id,
                    "manager_approved_on": fields.Datetime.now(),
                }
            )
            req._approve_and_procure()
        return True

    def _approve_and_procure(self):
        self.ensure_one()
        self.state = "approved"
        self._run_procurement()
        summary = []
        if self.purchase_order_count:
            summary.append("%d RFQ(s)" % self.purchase_order_count)
        if self.manufacturing_order_count:
            summary.append("%d Manufacturing Order(s)" % self.manufacturing_order_count)
        self.message_post(
            body="Requisition approved. %s generated."
            % (", ".join(summary) or "No procurement document")
        )
        template = self.env.ref(
            "construction_management.mail_template_requisition_approved",
            raise_if_not_found=False,
        )
        if template:
            template.send_mail(self.id, force_send=False)

    def action_reject(self):
        self._ensure_group(GROUP_PM, "reject requisitions")
        for req in self:
            if req.state not in ("to_pm", "to_procurement", "to_manager"):
                raise UserError("Only pending requisitions can be rejected.")
            if not (req.reject_reason or "").strip():
                raise UserError(
                    "Please provide a rejection reason before rejecting."
                )
        self._clear_activities()
        self.write({"state": "rejected"})
        for req in self:
            req.message_post(body="Rejected: %s" % req.reject_reason)
            template = self.env.ref(
                "construction_management.mail_template_requisition_rejected",
                raise_if_not_found=False,
            )
            if template:
                template.send_mail(req.id, force_send=False)
        return True

    def action_cancel(self):
        for req in self:
            if req.state == "approved":
                raise UserError(
                    "Approved requisitions with RFQs cannot be cancelled here."
                )
        self._clear_activities()
        self.write({"state": "cancelled"})
        return True

    def action_reset_draft(self):
        for req in self:
            if req.state not in ("rejected", "cancelled"):
                raise UserError(
                    "Only rejected or cancelled requisitions can be reset."
                )
        self.write(
            {
                "state": "draft",
                "pm_approver_id": False,
                "pm_approved_on": False,
                "procurement_approver_id": False,
                "procurement_approved_on": False,
                "manager_approver_id": False,
                "manager_approved_on": False,
                "reject_reason": False,
            }
        )
        return True

    # ------------------------------------------------------------------
    # Procurement (buy vs make)
    # ------------------------------------------------------------------
    def _analytic_distribution(self):
        self.ensure_one()
        account = self.project_id.account_id
        return {str(account.id): 100.0} if account else False

    def _run_procurement(self):
        """Route each line to Manufacturing (has a BoM) or Purchase (Buy)."""
        for req in self:
            distribution = req._analytic_distribution()
            products = req.line_ids.mapped("product_id")
            boms = self.env["mrp.bom"].sudo()._bom_find(
                products, company_id=req.company_id.id
            )
            buy_lines = req.line_ids.filtered(lambda l: not boms.get(l.product_id))
            make_lines = req.line_ids.filtered(lambda l: boms.get(l.product_id))
            req._generate_rfq(buy_lines, distribution)
            req._generate_manufacturing_orders(make_lines, boms, distribution)

    def _generate_rfq(self, lines, distribution):
        self.ensure_one()
        if not lines:
            return
        PurchaseOrder = self.env["purchase.order"].sudo()
        lines_by_vendor = {}
        for line in lines:
            seller = line.product_id._select_seller(quantity=line.product_qty)
            vendor = seller.partner_id if seller else False
            if not vendor:
                raise UserError(
                    "No vendor is configured for the purchased product '%s'. "
                    "Set a vendor or a Bill of Materials before approval."
                    % line.product_id.display_name
                )
            lines_by_vendor.setdefault(vendor, []).append(line)

        created_orders = self.env["purchase.order"]
        for vendor, vlines in lines_by_vendor.items():
            order_lines = []
            for line in vlines:
                line_vals = {
                    "product_id": line.product_id.id,
                    "name": line.name or line.product_id.display_name,
                    "product_qty": line.product_qty,
                    "product_uom": line.product_uom_id.id,
                    "price_unit": line.price_unit,
                    "date_planned": fields.Datetime.now(),
                }
                if distribution:
                    line_vals["analytic_distribution"] = distribution
                order_lines.append((0, 0, line_vals))
            order = PurchaseOrder.create({
                "partner_id": vendor.id,
                "origin": self.name,
                "company_id": self.company_id.id,
                "order_line": order_lines,
            })
            created_orders |= order
        self.purchase_order_ids = [(4, o.id) for o in created_orders]

    def _generate_manufacturing_orders(self, lines, boms, distribution):
        self.ensure_one()
        if not lines:
            return
        Production = self.env["mrp.production"].sudo()
        has_analytic = "analytic_distribution" in Production._fields
        created_mos = self.env["mrp.production"]
        for line in lines:
            mo_vals = {
                "product_id": line.product_id.id,
                "product_qty": line.product_qty,
                "product_uom_id": (
                    line.product_uom_id.id or line.product_id.uom_id.id
                ),
                "bom_id": boms.get(line.product_id).id,
                "origin": self.name,
                "company_id": self.company_id.id,
            }
            if has_analytic and distribution:
                mo_vals["analytic_distribution"] = distribution
            created_mos |= Production.create(mo_vals)
        self.manufacturing_order_ids = [(4, m.id) for m in created_mos]

    def action_view_purchase_orders(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Purchase Orders",
            "res_model": "purchase.order",
            "view_mode": "list,form",
            "domain": [("id", "in", self.purchase_order_ids.ids)],
        }

    def action_view_manufacturing_orders(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Manufacturing Orders",
            "res_model": "mrp.production",
            "view_mode": "list,form",
            "domain": [("id", "in", self.manufacturing_order_ids.ids)],
        }


class MaterialRequisitionLine(models.Model):
    _name = "construction.material.requisition.line"
    _description = "Construction Material Requisition Line"

    requisition_id = fields.Many2one(
        comodel_name="construction.material.requisition",
        string="Requisition",
        required=True,
        ondelete="cascade",
    )
    company_id = fields.Many2one(
        related="requisition_id.company_id",
        store=True,
        readonly=True,
    )
    product_id = fields.Many2one(
        comodel_name="product.product",
        string="Product",
        required=True,
    )
    name = fields.Char(string="Description")
    product_qty = fields.Float(
        string="Quantity",
        default=1.0,
        required=True,
    )
    product_uom_id = fields.Many2one(
        comodel_name="uom.uom",
        string="Unit of Measure",
    )
    price_unit = fields.Float(string="Estimated Unit Price")
    currency_id = fields.Many2one(
        related="requisition_id.currency_id",
        string="Currency",
        readonly=True,
    )
    price_subtotal = fields.Monetary(
        string="Subtotal",
        compute="_compute_price_subtotal",
        currency_field="currency_id",
        store=True,
    )

    @api.depends("product_qty", "price_unit")
    def _compute_price_subtotal(self):
        for line in self:
            line.price_subtotal = line.product_qty * line.price_unit

    @api.constrains("product_qty", "price_unit")
    def _check_line_values(self):
        for line in self:
            if line.product_qty <= 0:
                raise ValidationError("Quantity must be strictly positive.")
            if line.price_unit < 0:
                raise ValidationError("Estimated unit price cannot be negative.")

    @api.onchange("product_id")
    def _onchange_product_id(self):
        for line in self:
            if line.product_id:
                line.name = line.product_id.display_name
                line.product_uom_id = line.product_id.uom_id
                line.price_unit = line.product_id.standard_price
