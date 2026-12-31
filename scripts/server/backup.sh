#!/bin/sh
# Backs up the database, and proves every backup by restoring it.
#
#   backup.sh once    make one backup now
#   backup.sh loop    make one every day, trying again hourly after a problem
#
# Runs in the "backup" container. Uses the usual PG* variables, and:
#   BACKUP_DIR        where to keep the backups
#   KEEP_DAYS         how long to keep them (30)
#   BACKUP_PING_URL   optional address to call after each good backup, so that a
#                     monitoring service can warn you when the calls stop
set -eu

BACKUP_DIR=${BACKUP_DIR:-/backups}
KEEP_DAYS=${KEEP_DAYS:-30}
TEST_DATABASE="${PGDATABASE}_restore_test"

umask 077

# What the database looks like: its version and the names of its tables
outline() {
    psql -d "$1" -qAtX -v ON_ERROR_STOP=1 \
        -c "SELECT version_num FROM alembic_version" \
        -c "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1"
}

backup() (
    set -eu
    name="siyeza-$(date +%Y%m%d-%H%M%S).dump"
    partial="$BACKUP_DIR/$name.partial"

    # Leave nothing half finished behind, whatever happens
    trap 'rm -f "$partial"; dropdb --if-exists "$TEST_DATABASE" 2>/dev/null' EXIT

    pg_dump -Fc -f "$partial"

    # A backup only counts once it has been restored
    dropdb --if-exists "$TEST_DATABASE" 2>/dev/null
    createdb "$TEST_DATABASE"
    pg_restore --exit-on-error --no-owner -d "$TEST_DATABASE" "$partial"

    # Two steps, because a failure inside [ ] would go unnoticed
    expected=$(outline "$PGDATABASE")
    restored=$(outline "$TEST_DATABASE")

    if [ "$expected" != "$restored" ]; then
        echo "The restored backup does not match the database" >&2
        exit 1
    fi

    mv "$partial" "$BACKUP_DIR/$name"
    touch "$BACKUP_DIR/last-success"

    # Only reached after a good backup, so the newest one is never deleted
    find "$BACKUP_DIR" -name 'siyeza-*.dump' -mtime "+$KEEP_DAYS" -delete

    echo "Backed up and test restored: $name"
)

ping() {
    if [ -n "${BACKUP_PING_URL:-}" ]; then
        wget -q -T 15 -O /dev/null "$BACKUP_PING_URL" ||
            echo "Could not reach BACKUP_PING_URL" >&2
    fi
}

is_due() {
    [ -z "$(find "$BACKUP_DIR" -name last-success -mmin -1430 2>/dev/null)" ]
}

mkdir -p "$BACKUP_DIR"

case "${1:-}" in
once)
    backup
    ping
    ;;
loop)
    # Stop at once when the container is stopped
    trap 'exit 0' TERM INT

    while true; do
        # A separate process, because "if" would switch off stopping at errors
        if is_due && ! sh "$0" once; then
            echo "BACKUP FAILED. Trying again in an hour." >&2
        fi

        sleep 3600 &
        wait $!
    done
    ;;
*)
    echo "Usage: backup.sh once|loop" >&2
    exit 2
    ;;
esac
