import pandas as pd
import glob

print("=== CEK FILE MONITOR ===")

monitor_files = glob.glob(r"D:\DataSkripsi\hasil\monitor_*.csv")

ok_monitor = 0
bad_monitor = []

for f in monitor_files:
    try:
        df = pd.read_csv(f, header=None)

        if len(df) == 0:
            bad_monitor.append((f, "kosong"))
            continue

        ok_monitor += 1

    except Exception as e:
        bad_monitor.append((f, str(e)))

print(f"Monitor OK : {ok_monitor}")
print(f"Monitor Rusak : {len(bad_monitor)}")

for x in bad_monitor[:10]:
    print(x)

print("\n=== CEK FILE PGBENCH ===")

pgbench_files = glob.glob(r"D:\DataSkripsi\hasil\pgbench_*.txt")

ok_pgbench = 0
bad_pgbench = []

for f in pgbench_files:
    try:
        with open(f, "r", encoding="utf-8") as fh:
            txt = fh.read()

        if "tps =" not in txt:
            bad_pgbench.append((f, "TPS tidak ditemukan"))
            continue

        if "latency average" not in txt:
            bad_pgbench.append((f, "latency tidak ditemukan"))
            continue

        ok_pgbench += 1

    except Exception as e:
        bad_pgbench.append((f, str(e)))

print(f"PGBENCH OK : {ok_pgbench}")
print(f"PGBENCH Rusak : {len(bad_pgbench)}")

for x in bad_pgbench[:10]:
    print(x)