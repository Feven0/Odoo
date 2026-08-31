# -*- coding: utf-8 -*-
"""Realistic demo data seeder for the Construction Management module.

Run via:  odoo shell -d <db> --no-http < scripts/seed_demo.py
Idempotent: guarded by the 'construction_management.demo_seeded' config param.
"""
import random
from datetime import date, timedelta

from odoo import fields as ofields

random.seed(42)

ICP = env["ir.config_parameter"].sudo()
if ICP.get_param("construction_management.demo_seeded") == "1":
    print(">>> Demo data already seeded. Skipping. "
          "(Unset 'construction_management.demo_seeded' to re-run.)")
else:
    company = env.company
    admin = env.ref("construction_management.user_construction_admin")
    categ = env.ref("construction_management.product_category_construction")
    today = ofields.Date.context_today(env["res.users"].browse(admin.id))
    ctx = {"tracking_disable": True, "mail_create_nosubscribe": True,
           "mail_notrack": True, "no_reset_password": True}

    Partner = env["res.partner"].with_context(ctx)
    Product = env["product.product"].with_context(ctx)
    Users = env["res.users"].with_context(ctx)
    Project = env["project.project"].with_context(ctx)
    # Requisitions & sales are driven as the construction admin so the
    # approval workflow's group checks and record rules pass.
    senv = env(user=admin.id, context=ctx)

    def storable_vals():
        vals = {"type": "consu", "purchase_ok": True, "sale_ok": True}
        if "is_storable" in env["product.template"]._fields:
            vals["is_storable"] = True
        return vals

    # ------------------------------------------------------------------
    # 1. Vendors (material suppliers)
    # ------------------------------------------------------------------
    vendor_defs = [
        "Derba Cement PLC", "Habesha Steel Mills", "East African Tiles PLC",
        "Kaliti Metal Products", "Dashen Aggregates", "National Timber & Ply",
    ]
    vendors = {}
    for name in vendor_defs:
        vendors[name] = Partner.create({
            "name": name, "is_company": True, "supplier_rank": 1,
            "company_type": "company", "email":
                name.split()[0].lower() + "@supplier.example.com",
        })
    print("Vendors:", len(vendors))

    # ------------------------------------------------------------------
    # 2. Clients
    # ------------------------------------------------------------------
    client_defs = [
        "Addis Ababa Housing Development", "Ovid Real Estate PLC",
        "Commercial Bank of Ethiopia", "Ministry of Urban Development",
        "Sheba Leather Industry PLC", "Ramada Hotel Group",
        "Blue Nile Trading PLC", "Green Park Residences",
    ]
    clients = []
    for name in client_defs:
        clients.append(Partner.create({
            "name": name, "is_company": True, "customer_rank": 1,
            "company_type": "company",
            "email": name.split()[0].lower() + "@client.example.com",
        }))
    print("Clients:", len(clients))

    # ------------------------------------------------------------------
    # 3. Materials (with vendor pricelists); one manufactured product.
    # ------------------------------------------------------------------
    # (name, cost, sale, vendor)
    material_defs = [
        ("Portland Cement 50kg", 850, 1000, "Derba Cement PLC"),
        ("Reinforcement Bar 12mm", 1200, 1450, "Habesha Steel Mills"),
        ("Reinforcement Bar 16mm", 1600, 1900, "Habesha Steel Mills"),
        ("Structural Steel Beam", 8500, 9800, "Kaliti Metal Products"),
        ("Hollow Concrete Block", 45, 60, "East African Tiles PLC"),
        ("Ceramic Floor Tile m2", 380, 520, "East African Tiles PLC"),
        ("River Sand m3", 900, 1150, "Dashen Aggregates"),
        ("Crushed Aggregate m3", 1100, 1350, "Dashen Aggregates"),
        ("Plywood Sheet 18mm", 1350, 1600, "National Timber & Ply"),
        ("Timber 2x4 m", 220, 300, "National Timber & Ply"),
        ("PVC Pipe 110mm", 540, 700, "Kaliti Metal Products"),
        ("Electrical Cable Roll", 3200, 3900, "Kaliti Metal Products"),
        ("Waterproofing Membrane", 2600, 3100, "East African Tiles PLC"),
        ("Emulsion Paint 20L", 1500, 1850, "Derba Cement PLC"),
    ]
    materials = {}
    for name, cost, sale, vendor in material_defs:
        p = Product.create(dict(storable_vals(), **{
            "name": name, "categ_id": categ.id,
            "standard_price": cost, "list_price": sale,
            "seller_ids": [(0, 0, {"partner_id": vendors[vendor].id,
                                   "price": cost, "min_qty": 1})],
        }))
        materials[name] = p
    print("Materials:", len(materials))

    # Manufactured product (routed to MRP because it has a BoM).
    precast = Product.create(dict(storable_vals(), **{
        "name": "Precast Concrete Panel", "categ_id": categ.id,
        "standard_price": 0.0, "list_price": 6500,
    }))
    env["mrp.bom"].with_context(ctx).create({
        "product_tmpl_id": precast.product_tmpl_id.id,
        "product_qty": 1.0, "type": "normal",
        "bom_line_ids": [
            (0, 0, {"product_id": materials["Portland Cement 50kg"].id,
                    "product_qty": 4}),
            (0, 0, {"product_id": materials["Reinforcement Bar 12mm"].id,
                    "product_qty": 2}),
            (0, 0, {"product_id": materials["River Sand m3"].id,
                    "product_qty": 0.5}),
        ],
    })
    print("Manufactured product + BoM: Precast Concrete Panel")

    # ------------------------------------------------------------------
    # 4. Role users (multi-employee roles)
    # ------------------------------------------------------------------
    def mkuser(name, login, group_xmlid, extra_groups=()):
        groups = [env.ref("base.group_user").id, env.ref(group_xmlid).id]
        for g in extra_groups:
            groups.append(env.ref(g).id)
        return Users.create({
            "name": name, "login": login, "password": "demo1234",
            "email": login + "@cornerstone.example.com",
            "groups_id": [(6, 0, groups)],
        })

    engineers = [
        mkuser("Samuel Girma", "engineer1",
               "construction_management.group_construction_site_engineer"),
        mkuser("Marta Bekele", "engineer2",
               "construction_management.group_construction_site_engineer"),
        mkuser("Yohannes Tadesse", "engineer3",
               "construction_management.group_construction_site_engineer"),
    ]
    pms = [
        mkuser("Helen Assefa", "pm1",
               "construction_management.group_construction_project_manager",
               ["project.group_project_manager"]),
        mkuser("Dawit Mekonnen", "pm2",
               "construction_management.group_construction_project_manager",
               ["project.group_project_manager"]),
    ]
    mkuser("Rahel Solomon", "procurement1",
           "construction_management.group_construction_procurement")
    mkuser("Abebe Kebede", "manager1",
           "construction_management.group_construction_manager")
    print("Role users created: 3 engineers, 2 PMs, 1 procurement, 1 manager")

    # ------------------------------------------------------------------
    # 5. Construction projects
    # ------------------------------------------------------------------
    # (name, type, contract_value, material_budget, site_address)
    project_defs = [
        ("Bole Airport Terminal Expansion", "infrastructure", 45_000_000,
         18_000_000, "Bole Intl Airport, Addis Ababa"),
        ("Sunrise Apartments Phase 2", "residential", 12_000_000,
         5_000_000, "CMC Road, Addis Ababa"),
        ("Mercato Commercial Complex", "commercial", 28_000_000,
         11_000_000, "Mercato, Addis Ababa"),
        ("Ring Road Rehabilitation Lot 3", "infrastructure", 60_000_000,
         24_000_000, "Southern Ring Road, Addis Ababa"),
        ("Sheba Leather Factory", "industrial", 22_000_000,
         9_000_000, "Modjo Industrial Zone"),
        ("Green Park Villas", "residential", 15_000_000,
         6_000_000, "Legetafo, Oromia"),
        ("CBE Headquarters Tower", "commercial", 80_000_000,
         30_000_000, "Ras Mekonnen Ave, Addis Ababa"),
        ("Adama Industrial Park Shed 5", "industrial", 18_000_000,
         7_000_000, "Adama Industrial Park"),
    ]
    projects = []
    for i, (name, ctype, cval, mbud, addr) in enumerate(project_defs):
        prj = Project.create({
            "name": name, "is_construction": True, "construction_type": ctype,
            "client_id": clients[i % len(clients)].id, "site_address": addr,
            "contract_value": cval, "material_budget": mbud,
            "user_id": pms[i % len(pms)].id,
            "site_engineer_ids": [(6, 0, [engineers[i % len(engineers)].id,
                                          engineers[(i + 1) % len(engineers)].id])],
        })
        projects.append(prj)
    print("Projects:", len(projects))

    # ------------------------------------------------------------------
    # 6. Material requisitions across every state, spread over ~10 months
    # ------------------------------------------------------------------
    Req = senv["construction.material.requisition"]
    buy_products = list(materials.values())

    def make_req(project, req_date, items, priority="0", urgency=None):
        lines = []
        for product, qty in items:
            lines.append((0, 0, {
                "product_id": product.id,
                "name": product.name,
                "product_qty": qty,
                "product_uom_id": product.uom_id.id,
                "price_unit": product.standard_price or product.list_price,
            }))
        vals = {
            "project_id": project.id, "date_request": req_date,
            "required_date": req_date + timedelta(days=random.randint(10, 45)),
            "requested_by": random.choice(engineers).id,
            "priority": priority, "line_ids": lines,
        }
        if urgency:
            vals["urgency_reason"] = urgency
        return Req.create(vals)

    def drive(req, target):
        if target == "draft":
            return
        if target == "cancelled":
            req.action_cancel()
            return
        req.action_submit()
        if target == "to_pm":
            return
        if target == "rejected":
            req.reject_reason = "Deferred to next quarter due to budget caps."
            req.action_reject()
            return
        req.action_approve_pm()
        if target == "to_procurement":
            return
        req.action_approve_procurement()  # -> approved or auto-escalated
        if target in ("approved", "to_manager"):
            if req.state == "to_manager" and target == "approved":
                req.action_approve_manager()
            return

    # Weighted target distribution (approved-heavy for a realistic backlog).
    targets = (["approved"] * 6 + ["to_procurement"] * 2 + ["to_pm"] * 2 +
               ["to_manager"] * 1 + ["draft"] * 2 + ["rejected"] * 1 +
               ["cancelled"] * 1)

    created = 0
    for prj in projects:
        n = random.randint(4, 7)
        for _ in range(n):
            target = random.choice(targets)
            req_date = today - timedelta(days=random.randint(5, 300))
            # Build a realistic basket.
            picks = random.sample(buy_products, random.randint(2, 4))
            items = [(p, float(random.randint(20, 400))) for p in picks]
            # ~1 in 5 approved reqs include the manufactured panel.
            if target == "approved" and random.random() < 0.2:
                items.append((precast, float(random.randint(10, 40))))
            priority = "1" if random.random() < 0.15 else "0"
            urgency = "Critical path activity on site." if priority == "1" else None
            try:
                req = make_req(prj, req_date, items, priority, urgency)
                drive(req, target)
                created += 1
            except Exception as e:  # noqa: BLE001 - keep seeding on isolated errors
                print("  ! skipped a requisition on %s: %s" % (prj.name, e))
    print("Requisitions created:", created)

    # Force one project clearly over its material budget for the KPI/alerts.
    over = projects[3]  # Ring Road Rehabilitation Lot 3
    big = make_req(
        over, today - timedelta(days=20),
        [(materials["Structural Steel Beam"], 2500.0),
         (materials["Reinforcement Bar 16mm"], 4000.0)],
    )
    drive(big, "approved")
    print("Over-budget scenario seeded on:", over.name)

    # ------------------------------------------------------------------
    # 7. Sales quotations & orders (exercise high-value approval + proforma)
    # ------------------------------------------------------------------
    SO = senv["sale.order"]
    saleable = [materials["Ceramic Floor Tile m2"],
                materials["Emulsion Paint 20L"],
                materials["Plywood Sheet 18mm"], precast,
                materials["Structural Steel Beam"]]
    so_count = 0
    for i in range(12):
        client = clients[i % len(clients)]
        nlines = random.randint(1, 3)
        olines = []
        for _ in range(nlines):
            p = random.choice(saleable)
            olines.append((0, 0, {
                "product_id": p.id,
                "product_uom_qty": float(random.randint(50, 800)),
                "price_unit": p.list_price,
                "discount": random.choice([0, 0, 5, 10, 20]),
            }))
        order = SO.create({
            "partner_id": client.id,
            "date_order": ofields.Datetime.now() - timedelta(
                days=random.randint(1, 120)),
            "order_line": olines,
        })
        try:
            stage = random.random()
            if stage < 0.4:
                pass  # leave as draft quotation
            else:
                order.action_request_approval()
                if order.needs_approval:
                    order.action_approve_quotation()
                if stage > 0.6:
                    order.action_confirm()  # becomes a sales order
            so_count += 1
        except Exception as e:  # noqa: BLE001
            print("  ! skipped a sale order: %s" % e)
    print("Sales orders/quotations created:", so_count)

    # ------------------------------------------------------------------
    ICP.set_param("construction_management.demo_seeded", "1")
    env.cr.commit()
    print(">>> SEEDING COMPLETE and committed.")
