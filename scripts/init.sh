#!/usr/bin/env bash
# Usage: scripts/init.sh                       asks for the name, server IPv4 and domain
#        NAME=myapp HOST=203.0.113.10 DOMAIN=example.com scripts/init.sh
#                                              no questions; leave HOST or DOMAIN empty to skip
# Renames the project everywhere it matters and writes a gitignored .env with new secrets.
# Safe to re-run: an existing .env keeps its secrets.
set -euo pipefail
cd "$(dirname "$0")/.."

fail() {
	echo "error: $*" >&2
	exit 1
}

current=$(sed -n 's/^name: *//p' compose.yaml)

ask() {
	local variable=$1 question=$2
	if [[ -z ${!variable+set} && -t 0 ]]; then
		read -r -p "$question " "${variable?}"
	fi
}
ask NAME "Project name [$current]:"
ask HOST "Server IPv4 for 'make deploy' (empty to skip):"
ask DOMAIN "Domain for HTTPS (empty = plain HTTP on the IP):"
name=${NAME:-$current}
HOST=${HOST:-}
DOMAIN=${DOMAIN:-}

[[ $name =~ ^[a-z][a-z0-9-]{1,30}$ ]] || fail "name must be 2-31 lowercase letters, digits or dashes, starting with a letter"
if [[ -n $HOST ]]; then
	source scripts/remote.sh
fi
if [[ -n $DOMAIN ]]; then
	[[ $DOMAIN =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$ ]] || fail "DOMAIN '$DOMAIN' is not a domain name"
fi

# rewrite <file> <sed expression>: portable in-place edit (GNU and BSD sed differ on -i)
rewrite() {
	sed -e "$2" "$1" >"$1.tmp" && cat "$1.tmp" >"$1" && rm "$1.tmp"
}

if [[ $name != "$current" ]]; then
	rewrite compose.yaml "s/^name: $current\$/name: $name/"
	rewrite .env.example "s/^PROJECT_NAME=$current\$/PROJECT_NAME=$name/"
	rewrite backend/app/core/config.py "s/os.getenv(\"PROJECT_NAME\", \"$current\")/os.getenv(\"PROJECT_NAME\", \"$name\")/"
	rewrite backend/pyproject.toml "s/^name = \"$current-backend\"\$/name = \"$name-backend\"/"
	rewrite backend/uv.lock "s/^name = \"$current-backend\"\$/name = \"$name-backend\"/"
	rewrite frontend/package.json "s/\"name\": \"$current-frontend\"/\"name\": \"$name-frontend\"/"
	rewrite frontend/index.html "s|<title>$current</title>|<title>$name</title>|"
	rewrite frontend/playwright.config.ts "s/$current-e2e-postgres/$name-e2e-postgres/"
	rewrite README.md "s/^# $current\$/# $name/"
	echo "renamed $current to $name"
fi

scripts/write-env.sh .env development
# set_env <key> <value>: replace the line or append it
set_env() {
	if grep -q "^$1=" .env; then
		rewrite .env "s|^$1=.*|$1=$2|"
	else
		echo "$1=$2" >>.env
	fi
}
set_env PROJECT_NAME "$name"
[[ -z $HOST ]] || set_env DEPLOY_HOST "$HOST"
[[ -z $DOMAIN ]] || set_env DEPLOY_DOMAIN "$DOMAIN"

echo "done. Next: make up"
[[ -z $HOST ]] || echo "deploy with: make deploy (HOST $HOST${DOMAIN:+, domain $DOMAIN})"
