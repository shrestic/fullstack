#!/usr/bin/env bash
# Usage: scripts/restore.sh backups/<file>.dump               restore the local stack
#        HOST=<ipv4> scripts/restore.sh backups/<file>.dump   restore the server (file on the server)
# Asks first, then replaces the database with the dump in a single transaction: if anything
# fails, the database is left exactly as it was.
set -euo pipefail
cd "$(dirname "$0")/.."

file=${1:-}
[[ $file =~ ^backups/[A-Za-z0-9._-]+\.dump$ ]] || {
	echo "usage: scripts/restore.sh backups/<file>.dump" >&2
	exit 1
}

confirm() {
	[[ ${RESTORE_CONFIRMED:-} == yes ]] && return
	local answer
	read -r -p "This replaces ALL data in the $1 database with $file. Type 'restore' to continue: " answer
	[[ $answer == restore ]] || {
		echo "cancelled, nothing changed"
		exit 1
	}
}

if [[ -n ${HOST:-} ]]; then
	source scripts/remote.sh
	confirm "server $HOST"
	remote "cd ~/$PROJECT/app && RESTORE_CONFIRMED=yes scripts/restore.sh '$file'"
	exit
fi

[[ -f $file ]] || {
	echo "error: $file not found" >&2
	exit 1
}
confirm local
docker compose stop backend
trap 'docker compose start backend' EXIT
# shellcheck disable=SC2016 # expanded inside the db container
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction --exit-on-error' <"$file"
echo "restored $file"
