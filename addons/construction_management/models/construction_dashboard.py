# -*- coding: utf-8 -*-
from odoo import api, fields, models

# Requisition states that are still "open" in the approval pipeline.
OPEN_STATES = ("draft", "to_pm", "to_procurement", "to_manager")


class ConstructionDashboard(models.AbstractModel):
    """Server-side aggregation layer for the admin analytics dashboard.

    Everything is aggregated in the database with read_group so the browser
    receives a small JSON payload instead of thousands of records.
    """

    _name = "construction.dashboard"
    _description = "Construction Analytics Dashboard"

    @api.model
    def get_dashboard_data(self):
        Project = self.env["project.project"]
        Req = self.env["construction.material.requisition"]

        projects = Project.search([("is_construction", "=", True)])
        currency = self.env.company.currency_id

        kpis = self._compute_kpis(projects, Req)
        return {
            "currency": {
                "symbol": currency.symbol,
                "position": currency.position,
            },
            "kpis": kpis,
            "charts": {
                "state": self._chart_requisitions_by_state(Req),
                "spend": self._chart_spend_breakdown(kpis),
                "budget": self._chart_budget_by_project(projects),
                "trend": self._chart_requisition_trend(Req),
                "type": self._chart_projects_by_type(Project),
                "fulfilment": self._chart_fulfilment(Req),
            },
        }

    # ------------------------------------------------------------------
    # KPI cards
    # ------------------------------------------------------------------
    def _compute_kpis(self, projects, Req):
        contract_value = sum(projects.mapped("contract_value"))
        material_budget = sum(projects.mapped("material_budget"))
        committed = sum(projects.mapped("amount_committed"))
        pending = sum(projects.mapped("amount_pending"))
        remaining = material_budget - committed
        utilization = (committed / material_budget * 100.0) if material_budget else 0.0

        open_count = Req.search_count([("state", "in", OPEN_STATES)])
        today = fields.Date.context_today(self)
        overdue = Req.search_count(
            [
                ("state", "in", OPEN_STATES),
                ("required_date", "!=", False),
                ("required_date", "<", today),
            ]
        )
        over_budget = sum(1 for p in projects if p.budget_remaining < 0)

        return {
            "total_projects": len(projects),
            "contract_value": contract_value,
            "material_budget": material_budget,
            "committed": committed,
            "pending": pending,
            "remaining": remaining,
            "utilization": round(utilization, 1),
            "open_requisitions": open_count,
            "overdue_requisitions": overdue,
            "projects_over_budget": over_budget,
        }

    # ------------------------------------------------------------------
    # Charts (each returns {labels: [...], datasets/values: [...]})
    # ------------------------------------------------------------------
    def _state_labels(self, Req):
        return dict(Req._fields["state"].selection)

    def _nav(self, res_model, domain, name):
        return {"res_model": res_model, "domain": domain, "name": name}

    def _chart_requisitions_by_state(self, Req):
        labels_map = self._state_labels(Req)
        groups = Req.read_group([], ["estimated_total:sum"], ["state"])
        labels, counts, values, nav = [], [], [], []
        for g in groups:
            label = labels_map.get(g["state"], g["state"])
            labels.append(label)
            counts.append(g["state_count"])
            values.append(round(g["estimated_total"] or 0.0, 2))
            nav.append(self._nav(
                "construction.material.requisition",
                g["__domain"],
                "%s Requisitions" % label,
            ))
        return {"labels": labels, "counts": counts, "values": values, "nav": nav}

    def _chart_spend_breakdown(self, kpis):
        return {
            "labels": ["Committed", "Pending", "Remaining"],
            "values": [
                round(kpis["committed"], 2),
                round(kpis["pending"], 2),
                round(max(kpis["remaining"], 0.0), 2),
            ],
            "nav": [
                self._nav(
                    "construction.material.requisition",
                    [("state", "=", "approved")],
                    "Committed Requisitions",
                ),
                self._nav(
                    "construction.material.requisition",
                    [("state", "in", ["to_pm", "to_procurement", "to_manager"])],
                    "Pending Requisitions",
                ),
                None,
            ],
        }

    def _chart_budget_by_project(self, projects):
        top = projects.sorted(key=lambda p: p.contract_value, reverse=True)[:8]
        return {
            "labels": top.mapped("name"),
            "contract_value": [round(p.contract_value, 2) for p in top],
            "material_budget": [round(p.material_budget, 2) for p in top],
            "committed": [round(p.amount_committed, 2) for p in top],
            "nav": [
                self._nav(
                    "construction.material.requisition",
                    [("project_id", "=", p.id)],
                    "%s Requisitions" % p.name,
                )
                for p in top
            ],
        }

    def _chart_requisition_trend(self, Req):
        groups = Req.read_group(
            [], ["estimated_total:sum"], ["date_request:month"]
        )
        labels, counts, values, nav = [], [], [], []
        for g in groups[-12:]:
            label = g["date_request:month"] or "Undated"
            labels.append(label)
            counts.append(g["date_request_count"])
            values.append(round(g["estimated_total"] or 0.0, 2))
            nav.append(self._nav(
                "construction.material.requisition",
                g["__domain"],
                "Requisitions \u2013 %s" % label,
            ))
        return {"labels": labels, "counts": counts, "values": values, "nav": nav}

    def _chart_projects_by_type(self, Project):
        labels_map = dict(Project._fields["construction_type"].selection)
        groups = Project.read_group(
            [("is_construction", "=", True)],
            ["contract_value:sum"],
            ["construction_type"],
        )
        labels, values, nav = [], [], []
        for g in groups:
            label = labels_map.get(g["construction_type"], "Unspecified")
            labels.append(label)
            values.append(g["construction_type_count"])
            nav.append(self._nav(
                "project.project",
                g["__domain"],
                "%s Projects" % label,
            ))
        return {"labels": labels, "values": values, "nav": nav}

    def _chart_fulfilment(self, Req):
        approved = Req.search([("state", "=", "approved")])
        po_ids = approved.mapped("purchase_order_ids").ids
        mo_ids = approved.mapped("manufacturing_order_ids").ids
        buy = sum(approved.mapped("purchase_order_count"))
        make = sum(approved.mapped("manufacturing_order_count"))
        return {
            "labels": ["Buy (RFQ)", "Make (MO)"],
            "values": [buy, make],
            "nav": [
                self._nav("purchase.order", [("id", "in", po_ids)], "Purchase Orders (RFQ)"),
                self._nav("mrp.production", [("id", "in", mo_ids)], "Manufacturing Orders"),
            ],
        }
