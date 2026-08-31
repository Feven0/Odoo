# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError

# Requisition states that consume/commit the material budget.
COMMITTED_STATES = ("approved",)
PENDING_STATES = ("to_pm", "to_procurement", "to_manager")


class ConstructionProject(models.Model):
    _inherit = "project.project"

    is_construction = fields.Boolean(string="Construction Project")
    construction_type = fields.Selection(
        selection=[
            ("residential", "Residential"),
            ("commercial", "Commercial"),
            ("infrastructure", "Infrastructure"),
            ("industrial", "Industrial"),
        ],
        string="Construction Type",
    )
    client_id = fields.Many2one(
        comodel_name="res.partner",
        string="Client",
        domain="[('is_company', 'in', [True, False])]",
    )
    site_address = fields.Char(string="Site Address")
    contract_value = fields.Monetary(
        string="Contract Value",
        currency_field="currency_id",
    )
    material_budget = fields.Monetary(
        string="Material Budget",
        currency_field="currency_id",
        help="Total budget allocated to material procurement for this project. "
             "Leave at 0 to disable budget enforcement.",
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        related="company_id.currency_id",
        string="Currency",
        readonly=True,
    )
    site_engineer_ids = fields.Many2many(
        comodel_name="res.users",
        relation="construction_project_site_engineer_rel",
        column1="project_id",
        column2="user_id",
        string="Site Engineers",
    )
    requisition_ids = fields.One2many(
        comodel_name="construction.material.requisition",
        inverse_name="project_id",
        string="Material Requisitions",
    )
    requisition_count = fields.Integer(
        string="Requisitions",
        compute="_compute_requisition_stats",
        store=True,
    )
    amount_committed = fields.Monetary(
        string="Committed",
        currency_field="currency_id",
        compute="_compute_requisition_stats",
        store=True,
        help="Value of approved material requisitions.",
    )
    amount_pending = fields.Monetary(
        string="Pending Approval",
        currency_field="currency_id",
        compute="_compute_requisition_stats",
        store=True,
        help="Value of requisitions still in the approval pipeline.",
    )
    budget_remaining = fields.Monetary(
        string="Budget Remaining",
        currency_field="currency_id",
        compute="_compute_requisition_stats",
        store=True,
    )
    budget_utilization = fields.Float(
        string="Budget Used (%)",
        compute="_compute_requisition_stats",
        store=True,
    )

    @api.depends(
        "material_budget",
        "requisition_ids.state",
        "requisition_ids.estimated_total",
    )
    def _compute_requisition_stats(self):
        for project in self:
            reqs = project.requisition_ids
            committed = sum(
                r.estimated_total for r in reqs if r.state in COMMITTED_STATES
            )
            pending = sum(
                r.estimated_total for r in reqs if r.state in PENDING_STATES
            )
            project.requisition_count = len(reqs)
            project.amount_committed = committed
            project.amount_pending = pending
            project.budget_remaining = project.material_budget - committed
            project.budget_utilization = (
                (committed / project.material_budget * 100.0)
                if project.material_budget
                else 0.0
            )

    @api.constrains("material_budget", "contract_value")
    def _check_budget_values(self):
        for project in self:
            if project.material_budget < 0:
                raise ValidationError("Material budget cannot be negative.")
            if project.contract_value < 0:
                raise ValidationError("Contract value cannot be negative.")
            if (
                project.contract_value
                and project.material_budget > project.contract_value
            ):
                raise ValidationError(
                    "Material budget (%s) cannot exceed the contract value (%s)."
                    % (project.material_budget, project.contract_value)
                )

    def action_view_requisitions(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Material Requisitions",
            "res_model": "construction.material.requisition",
            "view_mode": "list,form",
            "domain": [("project_id", "=", self.id)],
            "context": {"default_project_id": self.id},
        }
