# Deployment

Three supported paths, from cheapest to easiest:

| Option        | Approx. monthly cost | Setup time | Domain needed |
| ------------- | -------------------- | ---------- | ------------- |
| Hetzner VPS (CX22) + Docker Compose | €4.50 | ~15 min | yes |
| Fly.io (free tier works for MVP)    | $0–10  | ~10 min | optional (`*.fly.dev` works) |
| Railway (1-click)                    | ~$15   | ~5 min  | optional |

All three read from the same `.env` schema (`.env.prod.example` is the reference).

---

## Option A — Hetzner / any Ubuntu 22.04 VPS

**One-command bootstrap** (run as root on a fresh VPS):

```bash
curl -fsSL https://raw.githubusercontent.com/rpauts2/contentforge-ai/main/deploy/hetzner-setup.sh | bash
```

This installs Docker, creates a `deploy` user, enables the firewall, clones the repo to `/opt/contentforge`, and copies `.env.prod.example` → `.env`.

Then:

```bash
ssh deploy@<vps-ip>
cd /opt/contentforge
vi .env                                            # fill in DOMAIN_APP, DOMAIN_API, ACME_EMAIL, POSTGRES_PASSWORD, API keys
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml logs -f  # watch startup
```

DNS: point `DOMAIN_APP` and `DOMAIN_API` A records at the VPS IP **before** starting the stack. Traefik will auto-provision Let's Encrypt certs on first request.

**Updates**:

```bash
cd /opt/contentforge && git pull && docker compose -f docker-compose.prod.yml up -d --build
```

---

## Option B — Fly.io

Install `flyctl`: https://fly.io/docs/flyctl/install/

One-time setup (from the repo root):

```bash
fly auth login

# Backend + Postgres
fly apps create contentforge-backend
fly postgres create --name contentforge-db --region fra
fly postgres attach contentforge-db --app contentforge-backend
fly secrets set -a contentforge-backend \
    ADMIN_API_TOKEN=$(openssl rand -hex 32) \
    SECRET_KEY=$(openssl rand -hex 32) \
    GEMINI_API_KEY=... \
    OPENROUTER_API_KEY=... \
    TELEGRAM_BOT_TOKEN=...
fly deploy -c deploy/fly/backend.toml --dockerfile backend/Dockerfile --context backend

# Web
fly apps create contentforge-web
fly secrets set -a contentforge-web \
    NEXT_PUBLIC_API_URL=https://contentforge-backend.fly.dev
fly deploy -c deploy/fly/web.toml --dockerfile web/Dockerfile --context web

# Bot (no public ports)
fly apps create contentforge-bot
fly secrets set -a contentforge-bot \
    TELEGRAM_BOT_TOKEN=... \
    BACKEND_URL=https://contentforge-backend.fly.dev \
    ADMIN_API_TOKEN=<same-as-backend>
fly deploy -c deploy/fly/bot.toml --dockerfile bot/Dockerfile --context bot
```

Custom domains (optional):

```bash
fly certs create -a contentforge-web app.yourdomain.com
fly certs create -a contentforge-backend api.yourdomain.com
```

---

## Option C — Railway

`deploy/railway.json` defines all three services. In the Railway dashboard:

1. Create a new project from your GitHub repo (`rpauts2/contentforge-ai`).
2. Railway reads `deploy/railway.json` and proposes three services (backend, bot, web).
3. Add a Postgres plugin; copy the `DATABASE_URL` into the backend service env.
4. Fill in remaining env vars via the Railway UI (same schema as `.env.prod.example`).
5. Deploy.

---

## Post-deploy checklist

After the stack is up:

1. **Create your first user**: open `https://<DOMAIN_APP>/register` → sign up. The first registered user is automatically promoted to `plan=paid` for testing.
2. **Seed niches**: the backend seeds `crypto / business / health` on first start (see `backend/app/db/seed.py`).
3. **Telegram channel posting**: if you set `TELEGRAM_CHANNEL_ID`, add the bot as admin of that channel before first use.
4. **Stripe webhook**: create an endpoint at `https://<DOMAIN_API>/billing/webhook` in the Stripe dashboard, listening to `checkout.session.completed`. Copy the signing secret into `STRIPE_WEBHOOK_SECRET`.
5. **Scheduler**: `AUTO_GENERATE_ENABLED=false` by default so a fresh deploy doesn't burn API credits. Flip to `true` only after verifying end-to-end generation works.

## Troubleshooting

- **"No cert issued" after deploy**: DNS hasn't propagated yet. Let's Encrypt needs a valid A record pointing at the VPS. Check with `dig <DOMAIN_APP> +short`.
- **Backend 500 on first request**: Alembic migration failed. Check `docker compose logs backend` (Hetzner) or `fly logs -a contentforge-backend` (Fly).
- **Bot silently doesn't respond**: `TELEGRAM_BOT_TOKEN` wrong or bot not admin of the channel. Try `curl https://api.telegram.org/bot<TOKEN>/getMe`.
