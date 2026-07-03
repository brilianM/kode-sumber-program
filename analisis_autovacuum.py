"""
Analisis Data Eksperimen Autovacuum PostgreSQL
71220931 - Brilian Chrisalfpiet Madiuw
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')
import seaborn as sns
from scipy import stats
import pingouin as pg
import os
import re
import warnings
warnings.filterwarnings('ignore')

# ============================================================
# KONFIGURASI PATH
# ============================================================
DATA_DIR = r"D:\DataSkripsi\hasil"
OUTPUT_DIR = r"D:\DataSkripsi\output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

print("=" * 60)
print("ANALISIS DATA EKSPERIMEN AUTOVACUUM POSTGRESQL")
print("=" * 60)

# ============================================================
# LANGKAH 1: BACA DAN PARSE DATA PGBENCH
# ============================================================
print("\n[1] Membaca data pgbench...")

pgbench_records = []

for fname in os.listdir(DATA_DIR):
    if not fname.startswith("pgbench_") or not fname.endswith(".txt"):
        continue

    fpath = os.path.join(DATA_DIR, fname)

    # Parse nama file: pgbench_gp3_sf0.01_cl200_nt15_rep1.txt
    try:
        parts = fname.replace(".txt", "").split("_")
        storage  = parts[1]
        sf       = float(parts[2].replace("sf", ""))
        cl       = int(parts[3].replace("cl", ""))
        nt       = int(parts[4].replace("nt", ""))
        rep      = int(parts[5].replace("rep", ""))
    except Exception:
        print(f"  SKIP (nama tidak sesuai format): {fname}")
        continue

    with open(fpath, "r") as f:
        content = f.read()

    tps_match     = re.search(r"tps = ([\d.]+)", content)
    latency_match = re.search(r"latency average = ([\d.]+)", content)

    if tps_match and latency_match:
        pgbench_records.append({
            "storage":      storage,
            "scale_factor": sf,
            "cost_limit":   cl,
            "naptime":      nt,
            "replikasi":    rep,
            "tps":          float(tps_match.group(1)),
            "latency_ms":   float(latency_match.group(1))
        })
    else:
        print(f"  SKIP (data tidak lengkap): {fname}")

df_pgbench = pd.DataFrame(pgbench_records)
print(f"  Total record pgbench: {len(df_pgbench)}")

# ============================================================
# LANGKAH 2: BACA DAN PARSE DATA MONITORING
# ============================================================
print("\n[2] Membaca data monitoring...")

monitor_records = []

for fname in os.listdir(DATA_DIR):
    if not fname.startswith("monitor_") or not fname.endswith(".csv"):
        continue

    fpath = os.path.join(DATA_DIR, fname)

    try:
        parts = fname.replace(".csv", "").split("_")
        storage  = parts[1]
        sf       = float(parts[2].replace("sf", ""))
        cl       = int(parts[3].replace("cl", ""))
        nt       = int(parts[4].replace("nt", ""))
        rep      = int(parts[5].replace("rep", ""))
    except Exception:
        print(f"  SKIP: {fname}")
        continue

    try:
        df_tmp = pd.read_csv(fpath)
        if df_tmp.empty or len(df_tmp) < 5:
            continue

        # Hitung dead tuple maksimum dan rata-rata
        dead_max  = df_tmp["n_dead_tup"].max()
        dead_mean = df_tmp["n_dead_tup"].mean()

        # Cek apakah autovacuum terpicu
        av_col = "last_autovacuum"
        av_triggered = False
        if av_col in df_tmp.columns:
            unique_av = df_tmp[av_col].dropna().unique()
            av_triggered = not all(v == "never" for v in unique_av) and len(unique_av) > 1

        monitor_records.append({
            "storage":        storage,
            "scale_factor":   sf,
            "cost_limit":     cl,
            "naptime":        nt,
            "replikasi":      rep,
            "dead_tup_max":   dead_max,
            "dead_tup_mean":  dead_mean,
            "av_triggered":   av_triggered
        })
    except Exception as e:
        print(f"  ERROR {fname}: {e}")

df_monitor = pd.DataFrame(monitor_records)
print(f"  Total record monitor: {len(df_monitor)}")

# ============================================================
# LANGKAH 3: GABUNGKAN DATA
# ============================================================
print("\n[3] Menggabungkan data...")

df_full = df_pgbench.merge(
    df_monitor,
    on=["storage", "scale_factor", "cost_limit", "naptime", "replikasi"],
    how="inner"
)

print(f"  Total record gabungan: {len(df_full)}")
print(f"  Kolom: {list(df_full.columns)}")

# ============================================================
# LANGKAH 4: AGREGASI PER SKENARIO (RATA-RATA 3 REPLIKASI)
# ============================================================
print("\n[4] Agregasi per skenario...")

df_scenario = df_full.groupby(
    ["storage", "scale_factor", "cost_limit", "naptime"]
).agg(
    tps_mean        = ("tps",          "mean"),
    tps_std         = ("tps",          "std"),
    latency_mean    = ("latency_ms",   "mean"),
    latency_std     = ("latency_ms",   "std"),
    dead_mean       = ("dead_tup_mean","mean"),
    dead_std        = ("dead_tup_mean","std"),
    dead_max_mean   = ("dead_tup_max", "mean"),
    av_triggered    = ("av_triggered", "any")
).reset_index()

print(f"  Jumlah skenario unik: {len(df_scenario)}")
print(f"\n  Ringkasan TPS:")
print(df_scenario.groupby("storage")["tps_mean"].describe().round(2))

# ============================================================
# LANGKAH 5: SIMPAN DATA GABUNGAN
# ============================================================
out_full     = os.path.join(OUTPUT_DIR, "data_full.csv")
out_scenario = os.path.join(OUTPUT_DIR, "data_scenario.csv")
df_full.to_csv(out_full, index=False)
df_scenario.to_csv(out_scenario, index=False)
print(f"\n[5] Data disimpan:")
print(f"  {out_full}")
print(f"  {out_scenario}")

# ============================================================
# LANGKAH 6: ANALISIS DESKRIPTIF
# ============================================================
print("\n[6] Analisis deskriptif...")

# Tabel ringkasan per storage
for storage in ["gp3", "io2"]:
    df_s = df_scenario[df_scenario["storage"] == storage]
    print(f"\n  === {storage.upper()} ===")
    print(f"  TPS    : min={df_s['tps_mean'].min():.2f}, "
          f"max={df_s['tps_mean'].max():.2f}, "
          f"mean={df_s['tps_mean'].mean():.2f}")
    print(f"  Latency: min={df_s['latency_mean'].min():.2f}ms, "
          f"max={df_s['latency_mean'].max():.2f}ms, "
          f"mean={df_s['latency_mean'].mean():.2f}ms")
    print(f"  Dead tuple mean: min={df_s['dead_mean'].min():.0f}, "
          f"max={df_s['dead_mean'].max():.0f}")

# ============================================================
# LANGKAH 7: VISUALISASI
# ============================================================
print("\n[7] Membuat visualisasi...")

fig, axes = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle("Analisis Performa Autovacuum PostgreSQL 17\ngp3 vs io2",
             fontsize=14, fontweight="bold")

colors = {"gp3": "#2196F3", "io2": "#FF5722"}

# Plot 1: TPS per scale_factor
ax = axes[0, 0]
for storage in ["gp3", "io2"]:
    d = df_scenario[df_scenario["storage"] == storage]
    d_grp = d.groupby("scale_factor")["tps_mean"].mean()
    ax.plot(d_grp.index.astype(str), d_grp.values,
            marker="o", label=storage, color=colors[storage])
    ax.fill_between(
        range(len(d_grp)),
        d.groupby("scale_factor")["tps_mean"].mean() -
        d.groupby("scale_factor")["tps_std"].mean(),
        d.groupby("scale_factor")["tps_mean"].mean() +
        d.groupby("scale_factor")["tps_std"].mean(),
        alpha=0.2, color=colors[storage]
    )
ax.set_title("TPS vs Scale Factor")
ax.set_xlabel("autovacuum_vacuum_scale_factor")
ax.set_ylabel("TPS (transaksi/detik)")
ax.legend()
ax.grid(True, alpha=0.3)

# Plot 2: Latency per cost_limit
ax = axes[0, 1]
for storage in ["gp3", "io2"]:
    d = df_scenario[df_scenario["storage"] == storage]
    d_grp = d.groupby("cost_limit")["latency_mean"].mean()
    ax.plot(d_grp.index.astype(str), d_grp.values,
            marker="s", label=storage, color=colors[storage])
ax.set_title("Latency vs Cost Limit")
ax.set_xlabel("autovacuum_vacuum_cost_limit")
ax.set_ylabel("Latency rata-rata (ms)")
ax.legend()
ax.grid(True, alpha=0.3)

# Plot 3: Dead tuple per naptime
ax = axes[1, 0]
for storage in ["gp3", "io2"]:
    d = df_scenario[df_scenario["storage"] == storage]
    d_grp = d.groupby("naptime")["dead_mean"].mean()
    ax.bar(
        [x + (0.3 if storage == "io2" else 0)
         for x in range(len(d_grp))],
        d_grp.values, width=0.3,
        label=storage, color=colors[storage], alpha=0.8
    )
ax.set_title("Rata-rata Dead Tuple vs Naptime")
ax.set_xlabel("autovacuum_naptime (detik)")
ax.set_ylabel("Rata-rata dead tuples")
ax.set_xticks([0.15, 1.15, 2.15])
ax.set_xticklabels(["15s", "30s", "60s"])
ax.legend()
ax.grid(True, alpha=0.3, axis="y")

# Plot 4: Box plot TPS gp3 vs io2
ax = axes[1, 1]
data_box = [
    df_full[df_full["storage"] == "gp3"]["tps"].values,
    df_full[df_full["storage"] == "io2"]["tps"].values
]
bp = ax.boxplot(data_box, labels=["gp3", "io2"],
                patch_artist=True)
for patch, color in zip(bp["boxes"], ["#2196F3", "#FF5722"]):
    patch.set_facecolor(color)
    patch.set_alpha(0.7)
ax.set_title("Distribusi TPS: gp3 vs io2")
ax.set_ylabel("TPS (transaksi/detik)")
ax.grid(True, alpha=0.3, axis="y")

plt.tight_layout()
fig_path = os.path.join(OUTPUT_DIR, "fig_overview.png")
plt.savefig(fig_path, dpi=300, bbox_inches="tight")
plt.close()
print(f"  Grafik disimpan: {fig_path}")

# ============================================================
# LANGKAH 8: UJI NORMALITAS
# ============================================================
print("\n[8] Uji normalitas (Shapiro-Wilk)...")

metrics  = ["tps", "latency_ms", "dead_tup_mean"]
norm_res = []

for metric in metrics:
    for storage in ["gp3", "io2"]:
        data = df_full[df_full["storage"] == storage][metric].dropna()
        if len(data) < 3:
            continue
        stat, p = stats.shapiro(data)
        norm_res.append({
            "Metrik":  metric,
            "Storage": storage,
            "Statistik W": round(stat, 4),
            "p-value": round(p, 4),
            "Normal (p>0.05)": "Ya" if p > 0.05 else "Tidak"
        })

df_norm = pd.DataFrame(norm_res)
print(df_norm.to_string(index=False))

# Tentukan metode statistik
semua_normal = all(r["Normal (p>0.05)"] == "Ya" for r in norm_res)
metode = "ANOVA Faktorial" if semua_normal else "Kruskal-Wallis"
print(f"\n  Metode yang digunakan: {metode}")

df_norm.to_csv(
    os.path.join(OUTPUT_DIR, "hasil_normalitas.csv"), index=False)

# ============================================================
# LANGKAH 9: UJI HIPOTESIS
# ============================================================
print(f"\n[9] Uji hipotesis ({metode})...")

hipotesis_res = []

for metric in metrics:
    if semua_normal:
        # ANOVA faktorial per storage
        for storage in ["gp3", "io2"]:
            d = df_full[df_full["storage"] == storage]
            try:
                aov = pg.anova(
                    data=d, dv=metric,
                    between=["scale_factor", "cost_limit", "naptime"],
                    detailed=True
                )
                for _, row in aov.iterrows():
                    if row["Source"] != "Residual":
                        hipotesis_res.append({
                            "Storage": storage,
                            "Metrik":  metric,
                            "Faktor":  row["Source"],
                            "F":       round(row.get("F", 0), 3),
                            "p-value": round(row["p-unc"], 4),
                            "Signifikan": "Ya" if row["p-unc"] < 0.05 else "Tidak",
                            "Effect size (η²)": round(row.get("np2", 0), 4)
                        })
            except Exception as e:
                print(f"  ERROR ANOVA {storage} {metric}: {e}")
    else:
        # Kruskal-Wallis per faktor
        for faktor, kolom in [
            ("scale_factor", "scale_factor"),
            ("cost_limit",   "cost_limit"),
            ("naptime",      "naptime"),
            ("storage",      "storage")
        ]:
            groups = [
                df_full[df_full[kolom] == val][metric].dropna().values
                for val in df_full[kolom].unique()
            ]
            groups = [g for g in groups if len(g) > 0]
            if len(groups) < 2:
                continue
            try:
                stat, p = stats.kruskal(*groups)
                hipotesis_res.append({
                    "Storage": "semua",
                    "Metrik":  metric,
                    "Faktor":  faktor,
                    "H":       round(stat, 3),
                    "p-value": round(p, 4),
                    "Signifikan": "Ya" if p < 0.05 else "Tidak"
                })
            except Exception as e:
                print(f"  ERROR KW {faktor} {metric}: {e}")

df_hipotesis = pd.DataFrame(hipotesis_res)
print(df_hipotesis.to_string(index=False))
df_hipotesis.to_csv(
    os.path.join(OUTPUT_DIR, "hasil_hipotesis.csv"), index=False)

# ============================================================
# LANGKAH 10: COMPOSITE SCORE
# ============================================================
print("\n[10] Menghitung composite score...")

def min_max_norm(series):
    rng = series.max() - series.min()
    if rng == 0:
        return pd.Series([0.5] * len(series), index=series.index)
    return (series - series.min()) / rng

for storage in ["gp3", "io2"]:
    mask = df_scenario["storage"] == storage
    df_scenario.loc[mask, "tps_norm"] = \
        min_max_norm(df_scenario.loc[mask, "tps_mean"])
    df_scenario.loc[mask, "latency_norm"] = \
        1 - min_max_norm(df_scenario.loc[mask, "latency_mean"])
    df_scenario.loc[mask, "dead_norm"] = \
        1 - min_max_norm(df_scenario.loc[mask, "dead_mean"])

df_scenario["composite_score"] = (
    df_scenario["tps_norm"] +
    df_scenario["latency_norm"] +
    df_scenario["dead_norm"]
) / 3

# Top 5 per storage
print("\n  === TOP 5 KONFIGURASI GP3 ===")
top_gp3 = df_scenario[df_scenario["storage"] == "gp3"]\
    .nlargest(5, "composite_score")\
    [["scale_factor", "cost_limit", "naptime",
      "tps_mean", "latency_mean", "dead_mean", "composite_score"]]
print(top_gp3.round(4).to_string(index=False))

print("\n  === TOP 5 KONFIGURASI IO2 ===")
top_io2 = df_scenario[df_scenario["storage"] == "io2"]\
    .nlargest(5, "composite_score")\
    [["scale_factor", "cost_limit", "naptime",
      "tps_mean", "latency_mean", "dead_mean", "composite_score"]]
print(top_io2.round(4).to_string(index=False))

df_scenario.to_csv(
    os.path.join(OUTPUT_DIR, "data_scenario_scored.csv"), index=False)

# ============================================================
# LANGKAH 11: HEATMAP COMPOSITE SCORE
# ============================================================
print("\n[11] Membuat heatmap composite score...")

fig, axes = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle("Composite Score per Konfigurasi",
             fontsize=13, fontweight="bold")

for idx, storage in enumerate(["gp3", "io2"]):
    d = df_scenario[df_scenario["storage"] == storage]
    pivot = d.pivot_table(
        values="composite_score",
        index="scale_factor",
        columns="cost_limit",
        aggfunc="mean"
    )
    sns.heatmap(
        pivot, ax=axes[idx],
        annot=True, fmt=".3f",
        cmap="YlOrRd", vmin=0, vmax=1,
        linewidths=0.5
    )
    axes[idx].set_title(f"Composite Score — {storage.upper()}")
    axes[idx].set_xlabel("cost_limit")
    axes[idx].set_ylabel("scale_factor")

plt.tight_layout()
heatmap_path = os.path.join(OUTPUT_DIR, "fig_heatmap_score.png")
plt.savefig(heatmap_path, dpi=300, bbox_inches="tight")
plt.close()
print(f"  Heatmap disimpan: {heatmap_path}")

# ============================================================
# SELESAI
# ============================================================
print("\n" + "=" * 60)
print("ANALISIS SELESAI")
print("=" * 60)
print(f"\nOutput tersimpan di: {OUTPUT_DIR}")
print("File yang dihasilkan:")
for f in os.listdir(OUTPUT_DIR):
    fpath = os.path.join(OUTPUT_DIR, f)
    size  = os.path.getsize(fpath)
    print(f"  {f} ({size:,} bytes)")