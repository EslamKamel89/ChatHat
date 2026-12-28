# start docker services for dev environment

```bash
docker compose -f compose.yaml -f compose.dev.yaml up --build -d
```

# Run tests inside the container

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec api python -m pytest -v
```

# down command

```bash
docker compose -f compose.yaml -f compose.dev.yaml down
```

# command for creating migration

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec api \
  python -m alembic revision \
  --rev-id 0001_pgvector \
  -m "enable pgvector"
```

# command for applying the latest migration

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec api \
  python -m alembic upgrade head
```

# command for checking the last migration head

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec api \
  python -m alembic current
```

# command for creating migration using auto generation

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec api \
  python -m alembic revision --autogenerate \
  --rev-id 0002_organization_accounts \
  -m "Create organizations, users, and invitations"
```
