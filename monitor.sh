#!/bin/bash

SCENARIO=$1
HASIL_DIR="/home/ubuntu/hasil"
OUTPUT="$HASIL_DIR/monitor_${SCENARIO}.csv"

echo "timestamp,n_dead_tup,n_live_tup,\
last_autovacuum,kb_read_s,kb_wrtn_s,await_ms" \
> $OUTPUT

# Trap untuk pastikan monitor mati kalau parent mati
trap "exit 0" TERM INT

while true; do
    TS=$(date '+%Y-%m-%d %H:%M:%S')

    DEAD=$(sudo -u postgres psql -d benchmark \
        -t -A -F',' -c "
        SELECT n_dead_tup, n_live_tup,
            COALESCE(last_autovacuum::text, 'never')
        FROM pg_stat_user_tables
        WHERE relname = 'pgbench_accounts';
    " 2>/dev/null)

    DEVICE=$(df /var/lib/postgresql/17/main \
        | tail -1 | awk '{print $1}' \
        | sed 's|/dev/||')

    IO=$(iostat -d -x 1 1 2>/dev/null \
        | awk -v dev="$DEVICE" \
        '$1==dev{print $4","$5","$10; exit}')

    echo "$TS,$DEAD,$IO" >> $OUTPUT

    sleep 5
done
