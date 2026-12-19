#!/usr/bin/env bash
# Start a disposable local PostgreSQL cluster for the tenant-isolation tests (zero cost; no cloud).
#   source scripts/test_postgres.sh start   # exports BDA_TEST_PG_DSN
#   scripts/test_postgres.sh stop
# Postgres refuses to run as root, so under root the cluster runs as an unprivileged user.
set -euo pipefail
BIN=${PG_BIN:-$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)}
DIR=${BDA_PG_DIR:-${TMPDIR:-/tmp}/bda-pg}
PORT=${BDA_PG_PORT:-55432}
RUNAS=()
if [ "$(id -u)" = "0" ]; then
  id bdapg >/dev/null 2>&1 || useradd --system --no-create-home bdapg
  RUNAS=(runuser -u bdapg --)
fi

case "${1:-start}" in
  start)
    if [ ! -f "$DIR/PG_VERSION" ]; then
      mkdir -p "$DIR"; [ "${#RUNAS[@]}" -gt 0 ] && chown bdapg "$DIR"
      "${RUNAS[@]}" "$BIN/initdb" -D "$DIR" -U postgres --auth=trust -E UTF8 >/dev/null
    fi
    "${RUNAS[@]}" "$BIN/pg_ctl" -D "$DIR" -o "-p $PORT -k $DIR -c listen_addresses=127.0.0.1" -l "$DIR/log" -w start >/dev/null 2>&1 || true
    if ! "$BIN/pg_isready" -q -h 127.0.0.1 -p "$PORT"; then
      echo "postgres did not start; see $DIR/log" >&2
      return 1 2>/dev/null || exit 1
    fi
    export BDA_TEST_PG_DSN="host=127.0.0.1 port=$PORT user=postgres dbname=postgres"
    echo "postgres ready: $BDA_TEST_PG_DSN"
    ;;
  stop)
    "${RUNAS[@]}" "$BIN/pg_ctl" -D "$DIR" -m fast stop >/dev/null && echo "stopped"
    ;;
esac
