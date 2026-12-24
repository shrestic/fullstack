#!/bin/sh
# Usage: write-env.sh <env file> <development|production> [site address]
# Writes a new env file from .env.example with fresh random secrets. Never overwrites a file.
set -eu
target=$1
app_env=$2
site_address=${3:-:80}
example="$(dirname "$0")/../.env.example"

if [ -e "$target" ]; then
	echo "$target already exists: left unchanged"
	exit 0
fi
case $site_address in
	:*) cookie_secure=false ;;
	*) cookie_secure=true ;;
esac
if [ "$app_env" = production ]; then
	http_port=80 https_port=443
else
	http_port=8080 https_port=8443
fi
random_hex() { od -An -tx1 -N"$1" /dev/urandom | tr -d ' \n'; }

umask 077
sed -e "s|^APP_ENV=.*|APP_ENV=$app_env|" \
	-e "s|^SECRET_KEY=.*|SECRET_KEY=$(random_hex 32)|" \
	-e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(random_hex 24)|" \
	-e "s|^SITE_ADDRESS=.*|SITE_ADDRESS=$site_address|" \
	-e "s|^COOKIE_SECURE=.*|COOKIE_SECURE=$cookie_secure|" \
	-e "s|^HTTP_PORT=.*|HTTP_PORT=$http_port|" \
	-e "s|^HTTPS_PORT=.*|HTTPS_PORT=$https_port|" \
	"$example" >"$target"
echo "$target written with new secrets ($app_env, site $site_address)"
