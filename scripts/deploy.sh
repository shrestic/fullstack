#!/usr/bin/env bash
# Usage: HOST=203.0.113.10 [SSH_USER=root] [SSH_PORT=22] [SSH_KEY=~/.ssh/id_ed25519]
#        [SSH_KNOWN_HOSTS=file] [DOMAIN=example.com] scripts/deploy.sh
# Ships the committed HEAD to ~/<project>/app on a Linux server with Docker, then builds, backs up
# the database, migrates, starts and waits until every service is healthy.
# Safe to re-run. It never overwrites the server's .env and never deletes its data.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/remote.sh

DOMAIN=${DOMAIN:-}
if [[ -n $DOMAIN ]]; then
	[[ $DOMAIN =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$ ]] || fail "DOMAIN '$DOMAIN' is not a domain name"
	site_address=$DOMAIN
	url="https://$DOMAIN/"
else
	site_address=:80
	url="http://$HOST/ (plain HTTP, unencrypted)"
fi

commit=$(git rev-parse --short HEAD)
[[ -z $(git status --porcelain) ]] || echo "warning: uncommitted changes are not deployed, only $commit" >&2

echo "==> checking $SSH_USER@$HOST:$SSH_PORT"
remote 'docker compose version >/dev/null' ||
	fail "cannot run 'docker compose' on $HOST as $SSH_USER: check SSH access, that the host key is in known_hosts, and that Docker is installed"

echo "==> uploading $commit to ~/$PROJECT/app.new"
git archive --format=tar HEAD | remote "set -e
	mkdir -p ~/$PROJECT/backups
	chmod 700 ~/$PROJECT ~/$PROJECT/backups
	rm -rf ~/$PROJECT/app.new
	mkdir ~/$PROJECT/app.new
	tar -x -C ~/$PROJECT/app.new"

echo "==> building, backing up, migrating and starting"
remote "bash -s -- $PROJECT $site_address" <<'REMOTE' || fail "deploy of $commit to $HOST failed (see above)"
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
REMOTE

echo "==> deployed $commit: $url"
