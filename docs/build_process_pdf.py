#!/usr/bin/env python3
"""Build the Construction Management process guide PDF (with embedded diagrams)."""
import os
from weasyprint import HTML

BASE = os.path.dirname(os.path.abspath(__file__))
DIAG = os.path.join(BASE, "diagrams")
OUT = os.path.join(BASE, "Construction_Management_Process.pdf")


def img(name):
    return "file://" + os.path.join(DIAG, name)


CSS = """
@page { size: A4; margin: 2cm 1.8cm;
    @bottom-center { content: "Construction Management — Process Guide"; font-size: 9px; color: #888; }
    @bottom-right { content: "Page " counter(page) " / " counter(pages); font-size: 9px; color: #888; }
}
body { font-family: "DejaVu Sans", Arial, sans-serif; color: #222; font-size: 11px; line-height: 1.5; }
h1 { color: #084298; font-size: 26px; margin: 0 0 4px 0; }
h2 { color: #084298; font-size: 17px; border-bottom: 2px solid #cfe2ff; padding-bottom: 3px; margin-top: 22px; }
h3 { color: #2d6a4f; font-size: 13px; margin-top: 14px; }
.subtitle { color: #555; font-size: 13px; margin-bottom: 18px; }
.cover { text-align: center; margin-top: 6cm; }
.cover h1 { font-size: 34px; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 10px; font-weight: bold; }
.b-blue { background:#cfe2ff; color:#084298; } .b-amber{ background:#ffe08a; color:#7a5c00; }
.b-green{ background:#b7e4c7; color:#1b4332; } .b-red{ background:#ffb3b3; color:#8b0000; }
.b-grey{ background:#dcdcdc; color:#444; }
table { width: 100%; border-collapse: collapse; margin: 8px 0; }
th, td { border: 1px solid #d0d0d0; padding: 5px 7px; text-align: left; vertical-align: top; }
th { background: #f0f5ff; color: #084298; }
ul { margin: 4px 0 4px 0; padding-left: 18px; }
li { margin: 2px 0; }
.diagram-page { page-break-before: always; text-align: center; }
img.diagram { max-width: 100%; max-height: 23cm; }
.caption { color: #555; font-size: 10px; margin-top: 6px; font-style: italic; }
.note { background:#f7f7f9; border-left:4px solid #084298; padding:6px 10px; margin:8px 0; }
code { background:#f0f0f0; padding:1px 4px; border-radius:3px; font-size:10px; }
"""

HTML_DOC = f"""
<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>

<div class="cover">
  <h1>Construction Management</h1>
  <div class="subtitle">System Process Guide — Cornerstone Construction (Odoo 18)</div>
  <p>Projects · Material Requisitions · Multi-stage Approvals · Procurement · Manufacturing · Sales</p>
</div>

<h2>1. Overview</h2>
<p>The Construction Management module adds a construction operations layer on top of
standard Odoo (CRM, Sales, Purchase, Inventory, Manufacturing, Project, Accounting).
The core flow is <b>procure-to-project</b>: a site team requests materials, the request
passes through multi-stage approvals, and approved requests automatically become
purchase orders (buy) or manufacturing orders (make), with all costs tracked against
the project's analytic account and budget.</p>

<h2>2. Roles &amp; Responsibilities</h2>
<table>
  <tr><th>Role</th><th>Can do</th><th>Sees</th></tr>
  <tr><td>Site Engineer</td><td>Create &amp; submit material requisitions</td><td>Own requisitions + those on projects where assigned</td></tr>
  <tr><td>Project Manager</td><td>Approve at the PM stage; reject with reason</td><td>All requisitions</td></tr>
  <tr><td>Procurement Officer</td><td>Approve at Procurement stage; generate RFQs / MOs</td><td>All requisitions</td></tr>
  <tr><td>Construction Manager</td><td>Approve budget escalations &amp; high-value quotations; dashboards</td><td>All</td></tr>
  <tr><td>Administrator</td><td>Everything above + configuration (thresholds)</td><td>All</td></tr>
</table>
<div class="note">Roles are hierarchical: ticking <b>Administrator</b> grants every other
Construction right automatically. Any number of employees can hold each role.</div>

<h2>3. Sales &amp; Quotation Approval</h2>
<p>Quotations are captured from CRM leads. A quotation requires
<b>Construction Manager approval</b> before it can be confirmed when either:</p>
<ul>
  <li>its total exceeds the approval threshold (default <code>100,000</code>), or</li>
  <li>any line discount exceeds the discount threshold (default <code>15%</code>).</li>
</ul>
<p>Flow: <span class="badge b-amber">To Approve</span> → Manager approves →
<span class="badge b-green">Approved</span> → Confirm → Sales Order. Confirmation is
blocked until approval is granted.</p>

<h2>4. Construction Projects &amp; Budgets</h2>
<p>A project can be flagged as construction, adding type, client, site address,
contract value, site engineers, an <b>analytic account</b>, and a <b>material budget</b>.
The system tracks live <b>committed</b> (approved requisitions), <b>pending</b>
(in-approval) and <b>remaining</b> budget, plus utilisation %.</p>

<h2>5. Material Requisition Workflow — every stage</h2>
<table>
  <tr><th>Stage</th><th>Badge</th><th>Actor</th><th>What happens</th></tr>
  <tr><td>Draft</td><td><span class="badge b-blue">Draft</span></td><td>Site Engineer</td><td>Create requisition, add material lines</td></tr>
  <tr><td>Submit</td><td>—</td><td>Site Engineer</td><td>Validations: lines present, qty &gt; 0, UoM set, urgency justified, valid dates</td></tr>
  <tr><td>PM Approval</td><td><span class="badge b-amber">Pending</span></td><td>Project Manager</td><td>Approve → Procurement, or Reject (reason required)</td></tr>
  <tr><td>Procurement</td><td><span class="badge b-amber">Pending</span></td><td>Procurement Officer</td><td>Approve → budget/value check; or Reject</td></tr>
  <tr><td>Budget check</td><td>—</td><td>System</td><td>Over remaining budget OR total &gt; 200,000 → escalate to Manager</td></tr>
  <tr><td>Manager Approval</td><td><span class="badge b-amber">Pending</span></td><td>Construction Manager</td><td>Final approval for escalated requisitions</td></tr>
  <tr><td>Approved</td><td><span class="badge b-green">Approved</span></td><td>System</td><td>Auto-generate RFQ / Manufacturing Order</td></tr>
  <tr><td>Rejected</td><td><span class="badge b-red">Rejected</span></td><td>Approver</td><td>Reason mandatory; can Reset to Draft</td></tr>
  <tr><td>Cancelled</td><td><span class="badge b-grey">Cancelled</span></td><td>User</td><td>Can Reset to Draft</td></tr>
</table>
<p>Every stage change posts to the chatter, notifies the next responsible via an
activity, and sends an email at submit / approve / reject.</p>

<h2>6. Buy vs Make — automatic fulfilment</h2>
<p>On approval the system inspects each product's master data:</p>
<ul>
  <li><b>Has a Bill of Materials</b> → creates a <b>Manufacturing Order</b> (make).</li>
  <li><b>No BoM</b> → creates an <b>RFQ / Purchase Order</b> grouped by vendor (buy).</li>
</ul>
<p>A single requisition can produce both. Purchase order lines carry the project's
analytic distribution; manufacturing cost flows through component consumption and
workcenters. Every document links back via the requisition reference (origin).</p>

<h2>7. Cost Tracking &amp; Dashboards</h2>
<p>Receipts and production post to the project's <b>analytic account</b>, and the
project budget figures update live. Managers get a <b>Requisitions Analysis</b>
dashboard (graph &amp; pivot by project, status and value).</p>

<h2>8. Configuration</h2>
<p>The Construction Manager can edit the policy thresholds from
<b>Construction → Configuration → Settings</b>:</p>
<ul>
  <li>Quotation approval threshold (amount)</li>
  <li>Quotation discount threshold (%)</li>
  <li>Requisition manager-approval threshold (amount)</li>
</ul>

<div class="diagram-page">
  <h2>Appendix A — End-to-End System</h2>
  <img class="diagram" src="{img('01_end_to_end_system.png')}"/>
  <div class="caption">Sales → Project → Requisition approvals → Buy/Make fulfilment → project cost roll-up.</div>
</div>

<div class="diagram-page">
  <h2>Appendix B — Requisition Approval Stages</h2>
  <img class="diagram" src="{img('02_requisition_approval_stages.png')}"/>
  <div class="caption">Every stage and transition, colour-coded by status.</div>
</div>

<div class="diagram-page">
  <h2>Appendix C — Buy vs Make Fulfilment</h2>
  <img class="diagram" src="{img('03_buy_vs_make_fulfilment.png')}"/>
  <div class="caption">Post-approval routing to RFQ or Manufacturing Order, with cost roll-up.</div>
</div>

<div class="diagram-page">
  <h2>Appendix D — Sales Approval &amp; Roles</h2>
  <img class="diagram" src="{img('04_sales_approval_and_roles.png')}"/>
  <div class="caption">Quotation approval stages and the construction role hierarchy.</div>
</div>

</body></html>
"""

HTML(string=HTML_DOC, base_url=BASE).write_pdf(OUT)
print("PDF written:", OUT, os.path.getsize(OUT), "bytes")
