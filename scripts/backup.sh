#!/usr/bin/env bash
# Usage: scripts/backup.sh               dump the local stack's database
#        HOST=<ipv4> scripts/backup.sh   dump the server's database, kept on the server
# Writes backups/<UTC time>.dump (pg_dump custom format), owner-readable only, and keeps the
# newest BACKUP_KEEP (default 7).
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -n ${HOST:-} ]]; then
	source scripts/remote.sh
	remote "cd ~/$PROJECT/app && scripts/backup.sh"
	exit
fi

keep=${BACKUP_KEEP:-7}
umask 077
mkdir -p backups
file="backups/$(date -u +%Y%m%dT%H%M%SZ).dump"
# shellcheck disable=SC2016 # expanded inside the db container
if ! docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' >"$file.partial"; then
	rm -f "$file.partial"
	echo "error: backup failed, nothing written (is the db service running?)" >&2
	exit 1
fi
mv "$file.partial" "$file"
find backups -maxdepth 1 -name '*.dump' | sort -r | tail -n +$((keep + 1)) | xargs rm -f --
echo "backup written: $file"
