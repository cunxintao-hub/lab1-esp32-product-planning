# -*- coding: utf-8 -*-
"""图表生成（对应报告图1~图3）

图1  竞品价格分布与多模态功能对比（双子图）
图2  三套方案 ABM 得分分布（直方图 + 箱线图）
图3  三套方案五维指标雷达图
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
FIG = ROOT / "figures"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 200
plt.rcParams["savefig.bbox"] = "tight"

PALETTE = {"ESP32": "#4C78A8", "ESP32-S3": "#F58518", "定制SoC": "#54A24B"}
PLAN_COLORS = ["#9AA5B1", "#2F6FED", "#D9534F"]
# 图中使用的短名，避免长型号把左侧留白撑开
SHORT_NAME = {
    "ESP32-CAM (AI-Thinker)": "ESP32-CAM",
    "Freenove ESP32-S3 CAM套件": "Freenove S3 CAM",
    "XIAO ESP32S3 Sense": "XIAO S3 Sense",
    "地磁气象站套件": "气象站套件",
}


def fig1_competitor() -> Path:
    df = pd.read_csv(DATA / "competitors_clean.csv", encoding="utf-8-sig").sort_values("售价")
    df["短名"] = df["型号"].map(lambda s: SHORT_NAME.get(s, s))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.6), gridspec_kw={"width_ratios": [1.12, 1]})

    ax1.axvspan(0, 80, color="#EEF3FA", zorder=0)
    ax1.axvspan(150, max(df["售价"]) * 1.25, color="#FBF0F0", zorder=0)
    colors = [PALETTE.get(c, "#999999") for c in df["主控芯片"]]
    bars = ax1.barh(df["短名"], df["售价"], color=colors, height=0.62, zorder=2)
    for bar, price in zip(bars, df["售价"]):
        ax1.text(price + 6, bar.get_y() + bar.get_height() / 2, f"¥{price:.0f}",
                 va="center", fontsize=9)
    ax1.axvline(80, color="#888888", ls="--", lw=1)
    ax1.axvline(150, color="#888888", ls="--", lw=1)
    ax1.set_ylim(-1.7, len(df) - 0.4)
    for x, text in ((38, "≤80元"), (115, "80~150元"), (min(280, max(df["售价"]) * 1.05), ">150元")):
        ax1.text(x, -1.1, text, fontsize=8.5, color="#555555", ha="center")
    ax1.set_xlabel("售价（元）")
    ax1.set_title("(a) 竞品售价分布（按主控芯片着色）", fontsize=11)
    ax1.set_xlim(0, max(df["售价"]) * 1.18)
    handles = [plt.Rectangle((0, 0), 1, 1, color=v) for v in PALETTE.values()]
    ax1.legend(handles, list(PALETTE), fontsize=8.5, loc="lower right", frameon=False)
    ax1.grid(axis="x", alpha=0.25, zorder=1)

    feat_cols = [c for c in df.columns if c.startswith("功能_")]
    labels = [c.replace("功能_", "") for c in feat_cols]
    matrix = df[feat_cols].to_numpy()
    ax2.imshow(matrix, cmap="Blues", aspect="auto", vmin=0, vmax=1.6)
    ax2.set_xticks(range(len(labels)), labels, fontsize=9)
    ax2.set_yticks(range(len(df)), df["短名"], fontsize=8.5)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax2.text(j, i, "●" if matrix[i, j] else "○", ha="center", va="center",
                     fontsize=9, color="white" if matrix[i, j] else "#b9b9b9")
    ax2.set_title("(b) 多模态功能覆盖对比（●有 / ○无）", fontsize=11)

    fig.tight_layout()
    out = FIG / "fig1_competitor.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    return out


def fig2_scores() -> Path:
    df = pd.read_csv(RESULTS / "abm_scores.csv", encoding="utf-8-sig")
    names = [c for c in df.columns if c != "轮次"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.3), gridspec_kw={"width_ratios": [1.35, 1]})

    for name, color in zip(names, PLAN_COLORS):
        ax1.hist(df[name], bins=40, alpha=0.62, label=name, color=color, edgecolor="white", linewidth=0.3)
        ax1.axvline(df[name].mean(), color=color, ls="--", lw=1.4)
        ax1.text(df[name].mean(), ax1.get_ylim()[1] * 0.92, f" {df[name].mean():.1f}",
                 color=color, fontsize=9, ha="left")
    ax1.set_xlabel("ABM 综合得分")
    ax1.set_ylabel("频次（轮次）")
    ax1.set_title("(a) 1000 轮蒙特卡洛得分分布", fontsize=11)
    ax1.legend(fontsize=8.5, frameon=False)
    ax1.grid(axis="y", alpha=0.25)

    bp = ax2.boxplot([df[n] for n in names], tick_labels=[n.split("·")[0] for n in names],
                     patch_artist=True, widths=0.5, showmeans=True)
    for patch, color in zip(bp["boxes"], PLAN_COLORS):
        patch.set_facecolor(color)
        patch.set_alpha(0.65)
    ax2.set_ylabel("得分")
    ax2.set_title("(b) 三方案得分箱线图", fontsize=11)
    ax2.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    out = FIG / "fig2_scores.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig3_radar() -> Path:
    res = json.loads((RESULTS / "abm_results.json").read_text(encoding="utf-8"))
    dims = res["维度"]
    radar = res["雷达"]

    angles = np.linspace(0, 2 * np.pi, len(dims), endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(6.4, 5.6), subplot_kw={"polar": True})
    for (name, values), color in zip(radar.items(), PLAN_COLORS):
        vals = [values[d] for d in dims]
        vals += vals[:1]
        ax.plot(angles, vals, "o-", lw=1.8, ms=4, label=f"{name}（{res['指标统计'][name]['均值']}分）", color=color)
        ax.fill(angles, vals, color=color, alpha=0.12)

    ax.set_xticks(angles[:-1], dims, fontsize=10)
    ax.set_ylim(0, 100)
    ax.set_yticks([20, 40, 60, 80, 100], ["20", "40", "60", "80", "100"], fontsize=8, color="#888888")
    ax.set_title("三套方案五维指标雷达图（指标基线，满分100）", fontsize=11, pad=18)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.06), ncol=1, fontsize=8.5, frameon=False)

    fig.tight_layout()
    out = FIG / "fig3_radar.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def main() -> None:
    FIG.mkdir(exist_ok=True)
    for path in (fig1_competitor(), fig2_scores(), fig3_radar()):
        print(f"[ok] {path}")


if __name__ == "__main__":
    main()
