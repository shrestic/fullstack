# shellcheck shell=bash
# Sourced by deploy.sh, backup.sh and restore.sh: validates the target and defines `remote`.
# Inputs (environment): HOST (IPv4, required), SSH_USER (default root), SSH_PORT (default 22),
# SSH_KEY (optional private key file), SSH_KNOWN_HOSTS (optional known_hosts file).

fail() {
	echo "error: $*" >&2
	exit 1
}

is_ipv4() {
	local IFS=. octet
	[[ $1 =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || return 1
	for octet in $1; do
		((10#$octet <= 255)) || return 1
	done
}

SSH_USER=${SSH_USER:-root}
SSH_PORT=${SSH_PORT:-22}
is_ipv4 "${HOST:-}" || fail "HOST must be an IPv4 address such as 203.0.113.10, got '${HOST:-}'"
[[ $SSH_USER =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || fail "SSH_USER '$SSH_USER' is not a valid user name"
if ! [[ $SSH_PORT =~ ^[0-9]{1,5}$ ]] || ((SSH_PORT < 1 || SSH_PORT > 65535)); then
	fail "SSH_PORT '$SSH_PORT' is not a port"
fi

# Host key checking stays on: an unknown or changed server key stops the deploy.
ssh_options=(-p "$SSH_PORT" -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=15)
if [[ -n ${SSH_KEY:-} ]]; then
	[[ -r $SSH_KEY ]] || fail "SSH_KEY '$SSH_KEY' is not a readable file"
	ssh_options+=(-i "$SSH_KEY" -o IdentitiesOnly=yes)
fi
if [[ -n ${SSH_KNOWN_HOSTS:-} ]]; then
	[[ -r $SSH_KNOWN_HOSTS ]] || fail "SSH_KNOWN_HOSTS '$SSH_KNOWN_HOSTS' is not a readable file"
	ssh_options+=(-o UserKnownHostsFile="$SSH_KNOWN_HOSTS")
fi

# Project folder on the server: ~/<compose project name>/{app,backups,.env}
PROJECT=$(sed -n 's/^name: *//p' "$(dirname "${BASH_SOURCE[0]}")/../compose.yaml")
[[ $PROJECT =~ ^[a-z0-9][a-z0-9_-]*$ ]] || fail "cannot read the project name from compose.yaml"

# Callers build the remote command from validated values only
# shellcheck disable=SC2029
remote() {
	ssh "${ssh_options[@]}" "$SSH_USER@$HOST" "$@"
}
