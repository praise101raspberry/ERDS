#!/bin/bash
# Install the newest version from GitHub:  sudo scripts/server/update.sh
set -euo pipefail
cd "$(dirname "$0")/../.."

# In a function, because git replaces this file while it runs
main() {
    local before
    before=$(git rev-parse --short HEAD)

    echo "Making a backup first..."
    docker compose exec -T backup sh /scripts/backup.sh once

    git pull --ff-only

    if docker compose up --build --detach --wait --wait-timeout 300; then
        echo "Updated from $before to $(git rev-parse --short HEAD)."
    else
        echo "THE UPDATE FAILED. To see why: docker compose logs --tail 50 api" >&2
        echo "To go back: git checkout $before, restore the backup made just now" >&2
        echo "with scripts/server/restore.sh, then: docker compose up --build -d" >&2
        exit 1
    fi
}

main; exit
