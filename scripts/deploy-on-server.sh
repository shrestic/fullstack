#!/usr/bin/env bash
# Usage: deploy-on-server.sh <project> <site address>
# Run by deploy.sh on the server, from the freshly uploaded ~/<project>/app.new: builds, backs up,
# migrates, swaps app.new into app and waits for health. Stdin is /dev/null: nothing may read it.
set -euo pipefail
project=$1
site_address=$2
cd ~/"$project"

# First deploy only: the server keeps its own secrets, generated here and never sent anywhere
sh app.new/scripts/write-env.sh .env production "$site_address"
chmod 600 .env
ln -sfn ../.env app.new/.env
ln -sfn ../backups app.new/backups

cd app.new
docker compose build --pull
if docker volume inspect "${project}_db_data" >/dev/null 2>&1; then
	docker compose up -d --wait db
	scripts/backup.sh || {
		echo "error: backup failed: migrations not run, the running version is unchanged" >&2
		exit 1
	}
else
	echo "first deploy: no database yet, nothing to back up"
fi
docker compose run --rm backend alembic upgrade head

cd ..
rm -rf app.old
if [ -d app ]; then mv app app.old; fi
mv app.new app
cd app
if ! docker compose up -d --wait --wait-timeout 180 --remove-orphans; then
	docker compose ps
	docker compose logs --tail 40 backend frontend
	echo "error: services did not become healthy within 180 seconds" >&2
	exit 1
fi
docker compose ps
