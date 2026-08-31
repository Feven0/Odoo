# Odoo 18 Community (Docker)

Local Odoo 18.0 Community Edition running via Docker Compose with PostgreSQL 16.

## Start

```bash
docker compose up -d
```

Then open http://localhost:8069

On first load, create a database:
- Master Password: `admin` (from `config/odoo.conf`)
- Fill in database name, email, and password for the admin user.

## Common commands

```bash
docker compose up -d        # start in background
docker compose logs -f odoo # follow Odoo logs
docker compose stop         # stop containers (keeps data)
docker compose down         # remove containers (named volumes keep data)
docker compose down -v      # remove containers AND data volumes (fresh start)
```

## Custom modules

Put your modules in `addons/` — it's mounted to `/mnt/extra-addons` inside the
container. After adding a module, update the apps list (Apps menu, in developer
mode) or restart with:

```bash
docker compose restart odoo
```

## Layout

- `docker-compose.yml` — Odoo + PostgreSQL services
- `config/odoo.conf` — Odoo server configuration
- `addons/` — your custom modules
