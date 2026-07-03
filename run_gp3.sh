#!/bin/bash

HASIL_DIR="/home/ubuntu/hasil"
DB="benchmark"
LOG="/home/ubuntu/experiment_gp3.log"
REPLIKASI=3
STORAGE="gp3"
EXPECTED_MOUNT="/mnt/gp3"

mkdir -p $HASIL_DIR

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" \
    | tee -a $LOG
}

verify_storage() {
    MOUNT=$(df /var/lib/postgresql/17/main \
        | tail -1 | awk '{print $6}')
    if [ "$MOUNT" != "$EXPECTED_MOUNT" ]; then
        log "ERROR: Storage salah!"
        log "Expected : $EXPECTED_MOUNT"
        log "Actual   : $MOUNT"
        df -h /var/lib/postgresql/17/main \
            | tee -a $LOG
        exit 1
    fi
    log "✓ Storage terverifikasi: $MOUNT"
}

set_config() {
    local sf=$1 cl=$2 nt=$3
    sudo -u postgres psql -d $DB -c \
        "ALTER SYSTEM SET \
        autovacuum_vacuum_scale_factor = $sf;" \
        >> $LOG 2>&1
    sudo -u postgres psql -d $DB -c \
        "ALTER SYSTEM SET \
        autovacuum_vacuum_cost_limit = $cl;" \
        >> $LOG 2>&1
    sudo -u postgres psql -d $DB -c \
        "ALTER SYSTEM SET \
        autovacuum_naptime = '${nt}s';" \
        >> $LOG 2>&1
    sudo systemctl restart postgresql@17-main
    sleep 60
}

reset_db() {
    sudo -u postgres psql -d $DB -c \
        "TRUNCATE pgbench_history;" >> $LOG 2>&1
    sudo -u postgres psql -d $DB -c \
        "VACUUM pgbench_accounts;" >> $LOG 2>&1
    sudo -u postgres psql -d $DB -c \
        "VACUUM pgbench_tellers;" >> $LOG 2>&1
    sudo -u postgres psql -d $DB -c \
        "VACUUM pgbench_branches;" >> $LOG 2>&1
    sleep 10
}

run_scenario() {
    local sf=$1 cl=$2 nt=$3 rep=$4
    local name="${STORAGE}_sf${sf}_cl${cl}_nt${nt}_rep${rep}"

    log ">>> MULAI: $name"
    set_config $sf $cl $nt
    reset_db

    /home/ubuntu/monitor.sh $name &
    local MPID=$!

    # Trap: kalau script mati, monitor ikut mati
    trap "kill -9 $MPID 2>/dev/null" EXIT

    sudo -u postgres pgbench \
        -c 16 -j 4 -T 1800 \
        --no-vacuum \
        -d $DB \
        > $HASIL_DIR/pgbench_${name}.txt 2>&1

    kill -9 $MPID 2>/dev/null
    wait $MPID 2>/dev/null

    # Reset trap
    trap - EXIT

    log "<<< SELESAI: $name"
    log "-----------------------------------"
}

# ==========================================
# MULAI EKSPERIMEN
# ==========================================

# Verifikasi storage sebelum mulai apapun
verify_storage

# Verifikasi database ada
COUNT=$(sudo -u postgres psql -d $DB -t -c \
    "SELECT count(*) FROM pgbench_accounts;" \
    2>/dev/null | tr -d ' ')
if [ "$COUNT" -lt "100000000" ]; then
    log "ERROR: Database tidak valid! Count=$COUNT"
    exit 1
fi
log "✓ Database terverifikasi: $COUNT baris"

log "=============================="
log "MULAI EKSPERIMEN GP3 — 81 SKENARIO"
log "=============================="

TOTAL=0
for sf in 0.01 0.02 0.05; do
    for cl in 200 1000 2000; do
        for nt in 15 30 60; do
            for rep in $(seq 1 $REPLIKASI); do
                TOTAL=$((TOTAL + 1))
                log "=== Skenario $TOTAL/81 ==="
                run_scenario $sf $cl $nt $rep
            done
        done
    done
done

log "=============================="
log "SEMUA 81 SKENARIO GP3 SELESAI"
log "=============================="
