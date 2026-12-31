#!/bin/sh
# Replaces the database with a backup. Use restore.sh, which stops the app first.
#
# The backup goes into a new database, which only takes over once it is complete.
# The current one is kept as <name>_old, until the next restore.
set -eu

file=$1
new="${PGDATABASE}_new"
old="${PGDATABASE}_old"

run() {
    psql -d postgres -qX -v ON_ERROR_STOP=1 "$@"
}

dropdb --if-exists "$new"
createdb "$new"

if ! pg_restore --exit-on-error --no-owner -d "$new" "$file"; then
    dropdb --if-exists "$new"
    echo "The backup could not be restored. Nothing was changed." >&2
    exit 1
fi

dropdb --if-exists "$old"

run -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity
        WHERE datname = '$PGDATABASE' AND pid <> pg_backend_pid()" >/dev/null

# Both names change together, or not at all
run --single-transaction \
    -c "ALTER DATABASE \"$PGDATABASE\" RENAME TO \"$old\"" \
    -c "ALTER DATABASE \"$new\" RENAME TO \"$PGDATABASE\""

echo "Restored $(basename "$file"). The previous data is in the database $old."
