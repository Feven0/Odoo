/** @odoo-module **/

import { Component, onWillStart, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadJS } from "@web/core/assets";

const PALETTE = {
    draft: "#9aa0a6",
    to_pm: "#4285f4",
    to_procurement: "#a142f4",
    to_manager: "#fbbc04",
    approved: "#34a853",
    rejected: "#ea4335",
    cancelled: "#5f6368",
};
const CHART_COLORS = [
    "#4285f4", "#34a853", "#fbbc04", "#ea4335",
    "#a142f4", "#00acc1", "#ff7043", "#9e9d24",
];

export class ConstructionDashboard extends Component {
    static template = "construction_management.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ loading: true, error: null });
        this.charts = {};
        this.refs = {
            state: useRef("stateChart"),
            spend: useRef("spendChart"),
            budget: useRef("budgetChart"),
            trend: useRef("trendChart"),
            type: useRef("typeChart"),
            fulfilment: useRef("fulfilmentChart"),
        };

        onWillStart(async () => {
            await loadJS("/web/static/lib/Chart/Chart.js");
            try {
                this.data = await this.orm.call(
                    "construction.dashboard",
                    "get_dashboard_data",
                    []
                );
            } catch (e) {
                this.state.error = e.message || "Failed to load dashboard data";
            }
            this.state.loading = false;
        });

        onMounted(() => this.renderCharts());
        onWillUnmount(() => {
            Object.values(this.charts).forEach((c) => c && c.destroy());
        });
    }

    // --- formatting helpers -------------------------------------------------
    get kpis() {
        return (this.data && this.data.kpis) || {};
    }

    formatMoney(value) {
        const cur = (this.data && this.data.currency) || { symbol: "" };
        const amount = Number(value || 0).toLocaleString(undefined, {
            minimumFractionDigits: 0,
            maximumFractionDigits: 0,
        });
        return cur.position === "after" ? `${amount} ${cur.symbol}` : `${cur.symbol} ${amount}`;
    }

    // --- navigation ---------------------------------------------------------
    openRequisitions(domain, name) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: name || "Material Requisitions",
            res_model: "construction.material.requisition",
            views: [[false, "list"], [false, "form"]],
            domain: domain || [],
            target: "current",
        });
    }

    openProjects() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Construction Projects",
            res_model: "project.project",
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            domain: [["is_construction", "=", true]],
            target: "current",
        });
    }

    openAnalysis() {
        this.action.doAction("construction_management.action_requisition_dashboard");
    }

    _openNav(target) {
        if (!target) {
            return;
        }
        const projectViews = [[false, "kanban"], [false, "list"], [false, "form"]];
        const listViews = [[false, "list"], [false, "form"]];
        this.action.doAction({
            type: "ir.actions.act_window",
            name: target.name,
            res_model: target.res_model,
            views: target.res_model === "project.project" ? projectViews : listViews,
            domain: target.domain || [],
            target: "current",
        });
    }

    // --- chart rendering ----------------------------------------------------
    renderCharts() {
        if (!this.data || !window.Chart) {
            return;
        }
        const c = this.data.charts;

        this._make("state", "doughnut", {
            labels: c.state.labels,
            datasets: [{
                data: c.state.counts,
                backgroundColor: c.state.labels.map((_, i) => CHART_COLORS[i % CHART_COLORS.length]),
                borderWidth: 0,
            }],
        }, { plugins: { legend: { position: "right" } } }, c.state.nav);

        this._make("spend", "doughnut", {
            labels: c.spend.labels,
            datasets: [{
                data: c.spend.values,
                backgroundColor: ["#34a853", "#fbbc04", "#4285f4"],
                borderWidth: 0,
            }],
        }, { plugins: { legend: { position: "right" } }, cutout: "60%" }, c.spend.nav);

        this._make("budget", "bar", {
            labels: c.budget.labels,
            datasets: [
                { label: "Contract Value", data: c.budget.contract_value, backgroundColor: "#4285f4" },
                { label: "Material Budget", data: c.budget.material_budget, backgroundColor: "#a142f4" },
                { label: "Committed", data: c.budget.committed, backgroundColor: "#34a853" },
            ],
        }, { scales: { y: { beginAtZero: true } } }, c.budget.nav);

        this._make("trend", "line", {
            labels: c.trend.labels,
            datasets: [
                {
                    label: "Requisitions",
                    data: c.trend.counts,
                    borderColor: "#4285f4",
                    backgroundColor: "rgba(66,133,244,.15)",
                    fill: true,
                    tension: 0.35,
                    yAxisID: "y",
                },
                {
                    label: "Estimated Value",
                    data: c.trend.values,
                    borderColor: "#34a853",
                    backgroundColor: "rgba(52,168,83,.1)",
                    fill: false,
                    tension: 0.35,
                    yAxisID: "y1",
                },
            ],
        }, {
            scales: {
                y: { beginAtZero: true, position: "left" },
                y1: { beginAtZero: true, position: "right", grid: { drawOnChartArea: false } },
            },
        }, c.trend.nav);

        this._make("type", "polarArea", {
            labels: c.type.labels,
            datasets: [{
                data: c.type.values,
                backgroundColor: c.type.labels.map((_, i) => CHART_COLORS[i % CHART_COLORS.length]),
            }],
        }, {}, c.type.nav);

        this._make("fulfilment", "doughnut", {
            labels: c.fulfilment.labels,
            datasets: [{
                data: c.fulfilment.values,
                backgroundColor: ["#4285f4", "#ff7043"],
                borderWidth: 0,
            }],
        }, { plugins: { legend: { position: "right" } } }, c.fulfilment.nav);
    }

    _make(key, type, data, options, nav) {
        const ref = this.refs[key];
        if (!ref || !ref.el) {
            return;
        }
        const baseOptions = Object.assign(
            { responsive: true, maintainAspectRatio: false },
            options || {}
        );
        if (nav && nav.length) {
            baseOptions.onClick = (evt, elements) => {
                if (elements && elements.length) {
                    this._openNav(nav[elements[0].index]);
                }
            };
            baseOptions.onHover = (evt, elements) => {
                const canvas = evt.native && evt.native.target;
                if (canvas) {
                    canvas.style.cursor =
                        elements && elements.length && nav[elements[0].index]
                            ? "pointer"
                            : "default";
                }
            };
        }
        this.charts[key] = new window.Chart(ref.el, {
            type,
            data,
            options: baseOptions,
        });
    }
}

registry.category("actions").add("construction_dashboard", ConstructionDashboard);
