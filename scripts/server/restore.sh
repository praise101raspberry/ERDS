#!/bin/bash
# Go back to a backup:  sudo scripts/server/restore.sh backups/siyeza-....dump
set -euo pipefail
cd "$(dirname "$0")/../.."

file=${1:-}

if [[ ! -f $file || $(dirname "$(realpath "$file")") != "$(realpath backups)" ]]; then
    echo "Choose a file from the backups folder:" >&2
    ls -1 backups/*.dump >&2 || true
    exit 2
fi

echo "This replaces everything in Siyeza with $(basename "$file")."
echo "Anything logged after that backup will no longer be shown."
read -rp "Type RESTORE to continue: " answer
[[ $answer == RESTORE ]] || { echo "Nothing was changed."; exit 1; }

# Whatever happens next, the app is started again
trap 'docker compose up --detach --wait --wait-timeout 180' EXIT

docker compose stop api
docker compose exec -T backup sh /scripts/restore-database.sh "/backups/$(basename "$file")"
