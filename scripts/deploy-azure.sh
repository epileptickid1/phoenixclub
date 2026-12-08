#!/usr/bin/env bash
# Run on the Azure VM as root, with the commit and existing checkout path.
set -euo pipefail
umask 077

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

[[ $# == 2 ]] || fail 'Usage: deploy-azure.sh COMMIT /absolute/path/to/phoenixclub'
revision=$1
checkout=$2
[[ "$revision" =~ ^[0-9a-f]{40}$ ]] || fail 'Expected a full Git commit SHA.'
[[ "$checkout" =~ ^/[A-Za-z0-9._/-]+$ ]] || fail 'Expected an absolute checkout path.'
(( EUID == 0 )) || fail 'Run this script using sudo or Azure VM Run Command.'

cd "$checkout"
[[ -d .git && -r .envs/app.env && -r .envs/azure.compose.yml ]] || fail 'The Azure checkout or its Compose settings are missing.'
exec 9>/run/phoenixclub-deploy.lock
flock -w 300 9 || fail 'Another deployment is running.'
umask 022

checkout_owner=$(stat -c '%U' .git)
repo_git=(git)
if [[ "$checkout_owner" != root ]]; then
    repo_git=(runuser -u "$checkout_owner" -- git)
fi
export GIT_TERMINAL_PROMPT=0
branch=$("${repo_git[@]}" branch --show-current)
[[ "$branch" == main ]] || fail 'The VM checkout must be on main.'
tracked_changes=$("${repo_git[@]}" status --porcelain --untracked-files=no)
[[ -z "$tracked_changes" ]] || fail 'The VM checkout has local edits to tracked files.'

"${repo_git[@]}" fetch --no-tags origin main
remote_revision=$("${repo_git[@]}" rev-parse FETCH_HEAD)
if [[ "$revision" != "$remote_revision" ]]; then
    printf 'PHOENIXCLUB_SUPERSEDED %s\n' "$revision"
    exit 0
fi

compose_files=docker-compose.yml:.envs/azure.compose.yml
compose=(docker compose --env-file .envs/app.env -f docker-compose.yml -f .envs/azure.compose.yml)
project_name() {
    "${compose[@]}" config --format json | python3 -c 'import json, sys; print(json.load(sys.stdin)["name"])'
}
project=$(project_name)
postgres=$("${compose[@]}" ps --status running -q postgres)
[[ -n "$postgres" ]] || fail 'The existing PostgreSQL container is not running for this Compose project.'

"${repo_git[@]}" merge --ff-only "$revision"
current_revision=$("${repo_git[@]}" rev-parse HEAD)
[[ "$current_revision" == "$revision" ]] || fail 'The checkout does not match the verified commit.'
[[ "$(project_name)" == "$project" ]] || fail 'The Compose project name changed.'

# Keep serving the current release while its replacement builds.
"${compose[@]}" build migrate backend frontend
"${compose[@]}" stop --timeout 30 frontend backend
if ! (
    umask 077
    COMPOSE_FILE="$compose_files" COMPOSE_PATH_SEPARATOR=: python3 scripts/backup.py --project "$project"
); then
    "${compose[@]}" start backend frontend
    fail 'Backup failed. The previous containers were restarted.'
fi

# Keep PostgreSQL and the upload volume. Apply migrations before starting the new API.
"${compose[@]}" run --rm --no-deps -T migrate
"${compose[@]}" up --no-deps -d --wait --wait-timeout 180 backend
"${compose[@]}" up --no-deps -d --wait --wait-timeout 60 frontend
printf 'PHOENIXCLUB_DEPLOYED %s\n' "$revision"
