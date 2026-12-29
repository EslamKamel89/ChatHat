# ChatHat development commands

## Bash helpers

From the repository root, paste this block once per terminal session. Keep the same terminal open for the commands below.

```bash
chathat_dev() {
  docker compose -f compose.yaml -f compose.dev.yaml "$@"
}

chathat_api() {
  chathat_dev exec api "$@"
}

chathat_db() {
  chathat_api python -m alembic "$@"
}
```

## Start the development stack

```bash
chathat_dev up --build -d
chathat_dev ps
```

## Run tests

Run one suite at a time. The persistence test restarts the isolated test-db service.

```bash
chathat_api python -m pytest -v
```

## Manage database migrations

### Check the database and migration history

Run `current` to see the applied revision and `heads` to see the latest revisions available in the repository.

```bash
chathat_db current
chathat_db heads
```

### Apply pending migrations

```bash
chathat_db upgrade head
```

### Create a migration

Choose one approach. Replace the example message with a description of your change. Alembic generates a fresh revision ID unless you supply a unique one with `--rev-id`.

Start with an empty migration to write the operations yourself.

```bash
chathat_db revision -m "Describe the schema change"
```

Or generate a draft from the model changes against an up-to-date database.

```bash
chathat_db revision --autogenerate -m "Describe the model change"
```

Review the generated file in `migrations/versions/` before applying it.

## Stop the development stack

This keeps the named database volumes.

```bash
chathat_dev down
```
