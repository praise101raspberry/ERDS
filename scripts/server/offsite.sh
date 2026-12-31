#!/bin/bash
# Copies the backups to another company's storage. Runs daily, from a timer.
# Set OFFSITE_REMOTE in .env to an rclone remote. See docs/go-live.md.
set -euo pipefail
cd "$(dirname "$0")/../.."

setting() {
    sed -n "s/^$1=//p" .env | tail -1
}

remote=$(setting OFFSITE_REMOTE)
ping_url=$(setting BACKUP_PING_URL)

if [[ -z $remote ]]; then
    echo "OFFSITE_REMOTE is not set, so backups exist ONLY on this server." >&2
    exit 1
fi

# Copies, and never deletes: a mistake here cannot remove the backups there
if ! rclone copy backups "$remote" --include 'siyeza-*.dump'; then
    [[ -z $ping_url ]] || curl -fsS -m 15 -o /dev/null "$ping_url/fail" || true
    echo "The backups could not be copied to $remote" >&2
    exit 1
fi

echo "Backups copied to $remote"
