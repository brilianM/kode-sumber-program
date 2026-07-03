"""
Analisis Data Eksperimen Autovacuum PostgreSQL - Versi 2
Tambahan: interaction effect, Q-Q plot, sensitivity composite score
71220931 - Brilian Chrisalfpiet Madiuw
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import os
import warnings
warnings.filterwarnings('ignore')

# ============================================================
# KONFIGURASI
# ============================================================
OUTPUT_DIR = r"D:\DataSkripsi\output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Baca data yang sudah dibuat script v1
df_full     = pd.read_csv(os.path.join(OUTPUT_DIR, "data_full.csv"))
df_scenario = pd.read_csv(
    os.path.join(OUTPUT_DIR, "data_scenario_scored.csv"))

print("=" * 60)
print("ANALISIS LANJUTAN V2 — AUTOVACUUM POSTGRESQL")
print("=" * 60)
print(f"  Total observasi : {len(df_full)}")
print(f"  Total skenario  : {len(df_scenario)}")

# ============================================================
# A. DISTRIBUSI PER SCALE_FACTOR (CEK BIMODAL)
# ============================================================
print("\n[A] Distribusi TPS per scale_factor...")

fig, axes = plt.subplots(2, 3, figsize=(10, 7))
fig.suptitle("Distribusi TPS per Scale Factor dan Storage",
             fontsize=13, fontweight="bold")

for row_idx, storage in enumerate(["gp3", "io2"]):
    for col_idx, sf in enumerate([0.01, 0.02, 0.05]):
        ax = axes[row_idx][col_idx]
        d  = df_full[
            (df_full["storage"]      == storage) &
            (df_full["scale_factor"] == sf)
        ]["tps"]

        ax.hist(d, bins=10, color="#2196F3" if storage=="gp3"
                else "#FF5722", alpha=0.7, edgecolor="black")
        ax.axvline(d.mean(),   color="red",  linestyle="--",
                   label=f"Mean={d.mean():.0f}")
        ax.axvline(d.median(), color="green", linestyle="-.",
                   label=f"Median={d.median():.0f}")
        ax.set_title(f"{storage.upper()} — sf={sf}")
        ax.set_xlabel("TPS")
        ax.set_ylabel("Frekuensi")
        ax.legend(fontsize=7)

        skew = d.skew()
        kurt = d.kurtosis()
        ax.text(0.02, 0.95, f"Skew={skew:.2f}\nKurt={kurt:.2f}",
                transform=ax.transAxes, fontsize=8,
                verticalalignment="top",
                bbox=dict(boxstyle="round", facecolor="wheat",
                          alpha=0.5))

plt.tight_layout()
path = os.path.join(OUTPUT_DIR, "fig_distribusi_tps.png")
plt.savefig(path, dpi=300, bbox_inches="tight")
plt.close()
print(f"  Disimpan: {path}")

# ============================================================
# B. Q-Q PLOT
# ============================================================
print("\n[B] Q-Q Plot normalitas...")

metrics_label = {
    "tps":           "TPS",
    "latency_ms":    "Latency (ms)",
    "dead_tup_mean": "Dead Tuple Mean"
}

fig, axes = plt.subplots(3, 2, figsize=(9, 11))
fig.suptitle("Q-Q Plot Uji Normalitas", fontsize=13,
             fontweight="bold")

for row_idx, metric in enumerate(metrics_label.keys()):
    for col_idx, storage in enumerate(["gp3", "io2"]):
        ax  = axes[row_idx][col_idx]
        d   = df_full[df_full["storage"] == storage][metric].dropna()
        res = stats.probplot(d, dist="norm")

        theo_q = res[0][0]
        samp_q = res[0][1]
        ax.scatter(theo_q, samp_q, alpha=0.6,
                   color="#2196F3" if storage=="gp3" else "#FF5722",
                   s=15)

        slope, intercept, r, p_val, se = stats.linregress(
            theo_q, samp_q)
        line_x = np.array([theo_q.min(), theo_q.max()])
        ax.plot(line_x, slope * line_x + intercept,
                "r--", alpha=0.8, label=f"R²={r**2:.3f}")

        ax.set_title(f"{metrics_label[metric]} — {storage.upper()}")
        ax.set_xlabel("Theoretical Quantiles")
        ax.set_ylabel("Sample Quantiles")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        stat_sw, p_sw = stats.shapiro(d)
        ax.text(0.02, 0.95,
                f"Shapiro-Wilk\nW={stat_sw:.3f}\np={p_sw:.4f}",
                transform=ax.transAxes, fontsize=7,
                verticalalignment="top",
                bbox=dict(boxstyle="round", facecolor="lightyellow",
                          alpha=0.8))

plt.tight_layout()
path = os.path.join(OUTPUT_DIR, "fig_qqplot.png")
plt.savefig(path, dpi=300, bbox_inches="tight")
plt.close()
print(f"  Disimpan: {path}")

# ============================================================
# C. SKEWNESS DAN KURTOSIS
# ============================================================
print("\n[C] Skewness dan Kurtosis...")

skew_res = []
for metric in metrics_label.keys():
    for storage in ["gp3", "io2"]:
        d     = df_full[df_full["storage"] == storage][metric].dropna()
        skew_res.append({
            "Metrik":    metric,
            "Storage":   storage,
            "Mean":      round(d.mean(), 2),
            "Median":    round(d.median(), 2),
            "Std":       round(d.std(), 2),
            "Skewness":  round(d.skew(), 3),
            "Kurtosis":  round(d.kurtosis(), 3),
            "Interpretasi Skew": (
                "Normal"   if abs(d.skew()) < 0.5 else
                "Moderat"  if abs(d.skew()) < 1.0 else
                "Tinggi"
            )
        })

df_skew = pd.DataFrame(skew_res)
print(df_skew.to_string(index=False))
df_skew.to_csv(
    os.path.join(OUTPUT_DIR, "hasil_distribusi.csv"), index=False)

# ============================================================
# D. INTERACTION EFFECT (KRUSKAL-WALLIS PER SUBGROUP)
# ============================================================
print("\n[D] Interaction effect analysis...")

print("\n  -- Pengaruh scale_factor DI MASING-MASING storage --")
interaction_res = []

for metric in ["tps", "latency_ms", "dead_tup_mean"]:
    for storage in ["gp3", "io2"]:
        d = df_full[df_full["storage"] == storage]
        groups = [
            d[d["scale_factor"] == sf][metric].values
            for sf in sorted(d["scale_factor"].unique())
        ]
        groups = [g for g in groups if len(g) > 0]
        if len(groups) < 2:
            continue
        stat, p = stats.kruskal(*groups)

        interaction_res.append({
            "Storage": storage,
            "Metrik":  metric,
            "Faktor":  "scale_factor",
            "H":       round(stat, 3),
            "p-value": round(p, 4),
            "Signifikan": "Ya" if p < 0.05 else "Tidak"
        })
        print(f"  {storage.upper()} | {metric} | "
              f"scale_factor → H={stat:.3f}, p={p:.4f} "
              f"({'SIGNIFIKAN' if p < 0.05 else 'Tidak'})")

print("\n  -- Pengaruh storage DI MASING-MASING scale_factor --")
for metric in ["tps", "latency_ms"]:
    for sf in sorted(df_full["scale_factor"].unique()):
        d = df_full[df_full["scale_factor"] == sf]
        g_gp3 = d[d["storage"] == "gp3"][metric].values
        g_io2 = d[d["storage"] == "io2"][metric].values
        if len(g_gp3) < 2 or len(g_io2) < 2:
            continue
        stat, p = stats.kruskal(g_gp3, g_io2)

        interaction_res.append({
            "Storage": f"gp3 vs io2",
            "Metrik":  metric,
            "Faktor":  f"storage @ sf={sf}",
            "H":       round(stat, 3),
            "p-value": round(p, 4),
            "Signifikan": "Ya" if p < 0.05 else "Tidak"
        })
        print(f"  sf={sf} | {metric} | "
              f"gp3 vs io2 → H={stat:.3f}, p={p:.4f} "
              f"({'SIGNIFIKAN' if p < 0.05 else 'Tidak'})")

df_interaction = pd.DataFrame(interaction_res)
df_interaction.to_csv(
    os.path.join(OUTPUT_DIR, "hasil_interaction.csv"), index=False)

# ============================================================
# E. BOXPLOT TPS PER scale_factor — GRAYSCALE FRIENDLY
# ============================================================
print("\n[E] Boxplot TPS per scale_factor...")

fig, axes = plt.subplots(1, 3, figsize=(10, 5))
fig.suptitle("Distribusi TPS per Scale Factor\n(gp3 vs io2)",
             fontsize=13, fontweight="bold")

styles = {
    "gp3": {"hatch": "///", "color": "white",
            "edgecolor": "black", "marker": "o"},
    "io2": {"hatch": "xxx", "color": "lightgray",
            "edgecolor": "black", "marker": "s"}
}

for idx, sf in enumerate([0.01, 0.02, 0.05]):
    ax = axes[idx]
    data_plot = []
    labels    = []
    for storage in ["gp3", "io2"]:
        d = df_full[
            (df_full["storage"]      == storage) &
            (df_full["scale_factor"] == sf)
        ]["tps"].values
        data_plot.append(d)
        labels.append(storage.upper())

    bp = ax.boxplot(data_plot, labels=labels,
                    patch_artist=True, notch=False)

    for patch, (storage, style) in zip(
        bp["boxes"], styles.items()
    ):
        patch.set_facecolor(style["color"])
        patch.set_hatch(style["hatch"])
        patch.set_edgecolor(style["edgecolor"])

    ax.set_title(f"scale_factor = {sf}")
    ax.set_ylabel("TPS (transaksi/detik)")
    ax.grid(True, alpha=0.3, axis="y")

    # Tambah nilai mean
    for i, d in enumerate(data_plot):
        ax.text(i + 1, np.mean(d),
                f"μ={np.mean(d):.0f}",
                ha="center", va="bottom", fontsize=8,
                color="red")

plt.tight_layout()
path = os.path.join(OUTPUT_DIR, "fig_boxplot_sf.png")
plt.savefig(path, dpi=300, bbox_inches="tight")
plt.close()
print(f"  Disimpan: {path}")

# ============================================================
# F. SENSITIVITY ANALYSIS COMPOSITE SCORE
# ============================================================
print("\n[F] Sensitivity analysis composite score...")

def min_max_norm(series):
    rng = series.max() - series.min()
    if rng == 0:
        return pd.Series([0.5]*len(series), index=series.index)
    return (series - series.min()) / rng

scenarios = {
    "Equal (1/3 each)":
        {"tps": 1/3, "lat": 1/3, "dead": 1/3},
    "TPS prioritas":
        {"tps": 0.5, "lat": 0.25, "dead": 0.25},
    "Latency prioritas":
        {"tps": 0.25, "lat": 0.5, "dead": 0.25},
    "Dead tuple prioritas":
        {"tps": 0.25, "lat": 0.25, "dead": 0.5},
}

sensitivity_res = []

for scen_name, weights in scenarios.items():
    df_tmp = df_scenario.copy()
    for storage in ["gp3", "io2"]:
        mask = df_tmp["storage"] == storage
        df_tmp.loc[mask, "tps_n"]  = min_max_norm(
            df_tmp.loc[mask, "tps_mean"])
        df_tmp.loc[mask, "lat_n"]  = 1 - min_max_norm(
            df_tmp.loc[mask, "latency_mean"])
        df_tmp.loc[mask, "dead_n"] = 1 - min_max_norm(
            df_tmp.loc[mask, "dead_mean"])

    df_tmp["score"] = (
        weights["tps"]  * df_tmp["tps_n"] +
        weights["lat"]  * df_tmp["lat_n"] +
        weights["dead"] * df_tmp["dead_n"]
    )

    for storage in ["gp3", "io2"]:
        best = df_tmp[df_tmp["storage"] == storage]\
            .nlargest(1, "score").iloc[0]
        sensitivity_res.append({
            "Skenario Bobot": scen_name,
            "Storage":        storage,
            "sf terbaik":     best["scale_factor"],
            "cl terbaik":     best["cost_limit"],
            "nt terbaik":     best["naptime"],
            "Score":          round(best["score"], 4)
        })

df_sensitivity = pd.DataFrame(sensitivity_res)
print(df_sensitivity.to_string(index=False))
df_sensitivity.to_csv(
    os.path.join(OUTPUT_DIR, "hasil_sensitivity.csv"), index=False)

print("\n  Interpretasi:")
print("  Kalau konfigurasi terbaik SAMA di semua skenario bobot")
print("  → hasil ROBUST dan bisa dipercaya")
print("  Kalau BERBEDA → composite score sensitif terhadap bobot")

# ============================================================
# G. TABEL RINGKASAN PER scale_factor
# ============================================================
print("\n[G] Ringkasan per scale_factor...")

summary_sf = df_full.groupby(
    ["storage", "scale_factor"]
).agg(
    tps_mean     = ("tps",          "mean"),
    tps_std      = ("tps",          "std"),
    latency_mean = ("latency_ms",   "mean"),
    latency_std  = ("latency_ms",   "std"),
    dead_mean    = ("dead_tup_mean","mean"),
    av_pct       = ("av_triggered", lambda x:
                    round(x.mean() * 100, 1))
).reset_index()

print(summary_sf.round(2).to_string(index=False))
summary_sf.to_csv(
    os.path.join(OUTPUT_DIR, "ringkasan_per_sf.csv"), index=False)

# ============================================================
# H. VISUALISASI INTERACTION EFFECT
# ============================================================
print("\n[H] Visualisasi interaction effect...")

fig, axes = plt.subplots(1, 2, figsize=(10, 5))
fig.suptitle("Interaction Effect: Storage × Scale Factor",
             fontsize=13, fontweight="bold")

linestyles = {"gp3": "-o", "io2": "--s"}

for idx, metric in enumerate(["tps_mean", "latency_mean"]):
    ax    = axes[idx]
    label = "TPS (transaksi/detik)" if metric == "tps_mean" \
            else "Latency rata-rata (ms)"
    title = "TPS" if metric == "tps_mean" else "Latency"

    for storage in ["gp3", "io2"]:
        d = df_scenario[df_scenario["storage"] == storage]
        d_grp = d.groupby("scale_factor")[metric].mean()
        d_std = d.groupby("scale_factor")[metric].std()

        ax.errorbar(
            d_grp.index.astype(str),
            d_grp.values,
            yerr=d_std.values,
            fmt=linestyles[storage],
            label=storage.upper(),
            capsize=5,
            color="black" if storage == "gp3" else "gray",
            markerfacecolor="black" if storage == "gp3"
                           else "white",
            linewidth=2
        )

    ax.set_title(f"Pengaruh scale_factor terhadap {title}")
    ax.set_xlabel("autovacuum_vacuum_scale_factor")
    ax.set_ylabel(label)
    ax.legend()
    ax.grid(True, alpha=0.3)

plt.tight_layout()
path = os.path.join(OUTPUT_DIR, "fig_interaction_sf.png")
plt.savefig(path, dpi=300, bbox_inches="tight")
plt.close()
print(f"  Disimpan: {path}")

# ============================================================
# SELESAI
# ============================================================
print("\n" + "=" * 60)
print("ANALISIS V2 SELESAI")
print("=" * 60)
print(f"\nOutput tersimpan di: {OUTPUT_DIR}")
print("\nFile baru yang dihasilkan:")
new_files = [
    "fig_distribusi_tps.png",
    "fig_qqplot.png",
    "hasil_distribusi.csv",
    "hasil_interaction.csv",
    "fig_boxplot_sf.png",
    "hasil_sensitivity.csv",
    "ringkasan_per_sf.csv",
    "fig_interaction_sf.png"
]
for f in new_files:
    fpath = os.path.join(OUTPUT_DIR, f)
    if os.path.exists(fpath):
        size = os.path.getsize(fpath)
        print(f"  {f} ({size:,} bytes)")