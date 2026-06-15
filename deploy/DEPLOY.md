# Deploying to AWS EC2

Single-instance Docker Compose deployment. This is the "not localhost" proof.
(The README's scaling section explains how this evolves past one box.)

## 1. Provision the instance
- **AMI:** Ubuntu 22.04 LTS
- **Type:** t3.small minimum (Postgres + Redis + API + worker + nginx need ~2 GB)
- **Security group (inbound):**
  - `22`  — SSH, **your IP only**
  - `80`  — HTTP, `0.0.0.0/0`
  - (`443` later if you add TLS)
- Postgres/Redis ports are **NOT** opened — they're only reachable inside the
  Docker network. Never expose 5432/6379 publicly.

## 2. Install Docker
```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-plugin git
sudo usermod -aG docker $USER && newgrp docker
```

## 3. Get the code + secrets
```bash
git clone <your-repo> field-ops && cd field-ops
cp deploy/.env.prod.example .env.prod
nano .env.prod          # set strong POSTGRES_PASSWORD + JWT_SECRET
#   JWT_SECRET: python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

## 4. Boot the stack
```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec api alembic upgrade head
docker compose -f docker-compose.prod.yml exec api python -m scripts.seed
```

## 5. Verify
```bash
curl http://<EC2_PUBLIC_IP>/health        # {"status":"ok","env":"production"}
```
Open `http://<EC2_PUBLIC_IP>/` for the dashboard. Point the Flutter app's
`AppConfig.baseUrl` at `http://<EC2_PUBLIC_IP>` and rebuild.

## 6. Run the index-profiling story (do this on real data)
```bash
docker compose -f docker-compose.prod.yml exec db psql -U fieldops -d fieldops
-- generate load first (run the app / a seeding script), then:
EXPLAIN ANALYZE
  SELECT * FROM location_pings WHERE agent_id = 1 ORDER BY recorded_at DESC LIMIT 50;
-- Drop idx_location_agent_time, re-run to see the Seq Scan, recreate it,
-- and screenshot both plans for the README.
```

## Hardening checklist (mention these in interviews)
- [ ] TLS via Caddy or certbot + a domain (then set CORS to that origin, drop `usesCleartextTraffic`)
- [ ] Managed Postgres (RDS) instead of a container for backups/failover
- [ ] `.env.prod` in a secrets manager (SSM Parameter Store), not on disk
- [ ] CloudWatch/Loki for logs; restart policies are already set
- [ ] Automated `alembic upgrade head` in a deploy step, not manual
