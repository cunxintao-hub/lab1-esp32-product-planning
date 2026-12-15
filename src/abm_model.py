# -*- coding: utf-8 -*-
"""ABM 多方案可行性推演（对应实验文档 4.2）

四类智能体（Mesa 3.x 实现）：
1. ConsumerAgent   —— 消费者：偏好权重来自 4.1.2 评论调研，逐方案打分；
2. CompetitorAgent —— 竞品：按调研得到的竞品能力基线形成竞争挤压，压低方案相对效用；
3. SupplyChainAgent—— 供应链：对 BOM 成本与供货稳定性施加波动；
4. TechnologyAgent —— 技术：对功耗续航、识别精度（功能实用性）施加扰动。

评价指标与权重（表6）：成本 20% / 便携性 25% / 功耗续航 25% / 功能实用性 20% / 量产可行性 10%

运行：python abm_model.py --rounds 1000 --consumers 500 --seed 42
输出：results/abm_scores.csv、results/abm_results.json
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from mesa import Agent, Model

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"

WEIGHTS = {"成本": 0.20, "便携性": 0.25, "功耗续航": 0.25, "功能实用性": 0.20, "量产可行性": 0.10}

# 三套方案的五维指标基线（0~1，越大越好），由 4.1 调研结论与表5 BOM 成本换算而来
PLANS = {
    "方案一·入门极简": {"成本": 0.95, "便携性": 0.66, "功耗续航": 0.70, "功能实用性": 0.45, "量产可行性": 0.95},
    "方案二·均衡全能": {"成本": 0.80, "便携性": 0.97, "功耗续航": 0.92, "功能实用性": 0.93, "量产可行性": 0.90},
    "方案三·高端全功能": {"成本": 0.55, "便携性": 0.60, "功耗续航": 0.58, "功能实用性": 1.00, "量产可行性": 0.68},
}

# 竞品能力基线（由竞品清洗数据折算的整体竞争力，0~1）与三档价格带
COMPETITOR_BASELINE = {"入门档竞品": 0.52, "中端档竞品": 0.78, "高端档竞品": 0.86}


class ConsumerAgent(Agent):
    """消费者智能体：按个人偏好权重给三套方案打分。"""

    def __init__(self, model: "MarketModel", weights: dict[str, float], budget_sensitivity: float):
        super().__init__(model)
        self.weights = weights
        self.budget_sensitivity = budget_sensitivity  # 学生群体价格更敏感

    def score(self, metrics: dict[str, float]) -> float:
        base = sum(self.weights[k] * metrics[k] for k in self.weights)
        # 价格敏感度：成本维度按个人预算敏感度加权修正
        base += (self.budget_sensitivity - 1.0) * self.weights["成本"] * (metrics["成本"] - 0.7)
        base *= random.uniform(0.95, 1.05)  # ±5% 个体偏好扰动
        return max(0.0, min(1.0, base)) * 100


class CompetitorAgent(Agent):
    """竞品智能体：模拟同价位竞品的挤压效应。"""

    def __init__(self, model: "MarketModel", name: str, strength: float):
        super().__init__(model)
        self.name = name
        self.strength = strength

    def pressure(self, plan_metrics: dict[str, float]) -> float:
        """方案综合能力低于竞品基线时产生折价，差距越大折价越重。"""
        plan_value = 0.6 * plan_metrics["功能实用性"] + 0.4 * plan_metrics["成本"]
        gap = self.strength - plan_value
        return max(0.75, 1.0 - 0.45 * gap) if gap > 0 else 1.0


class SupplyChainAgent(Agent):
    """供应链智能体：BOM 成本波动 + 供货稳定性风险。"""

    def __init__(self, model: "MarketModel", volatility: float = 0.08):
        super().__init__(model)
        self.volatility = volatility

    def shock(self) -> tuple[float, float]:
        # 成本上浮直接压低“成本”指标；供货不稳压低“量产可行性”
        cost_factor = 1.0 + random.uniform(-self.volatility, self.volatility)
        availability = random.uniform(0.93, 1.0)
        return cost_factor, availability


class TechnologyAgent(Agent):
    """技术智能体：功耗/散热与识别精度波动。"""

    def __init__(self, model: "MarketModel", power_sigma: float = 0.06, func_sigma: float = 0.05):
        super().__init__(model)
        self.power_sigma = power_sigma
        self.func_sigma = func_sigma

    def drift(self) -> tuple[float, float]:
        return (random.gauss(1.0, self.power_sigma), random.gauss(1.0, self.func_sigma))


class MarketModel(Model):
    """单轮 = 一次蒙特卡洛推演：先由技术/供应链扰动指标，再由消费者打分。"""

    def __init__(self, plans: dict[str, dict[str, float]], n_consumers: int = 500, seed: int | None = 42):
        super().__init__(rng=seed)
        if seed is not None:
            random.seed(seed)  # 个体扰动使用 stdlib random，需同源播种才能复现
        self.plan_baseline = {k: dict(v) for k, v in plans.items()}
        self.history: list[dict[str, float]] = []

        for name, strength in COMPETITOR_BASELINE.items():
            CompetitorAgent(self, name, strength)
        SupplyChainAgent(self)
        TechnologyAgent(self)

        for _ in range(n_consumers):
            weights = {
                k: max(0.05, v * random.uniform(0.75, 1.25)) for k, v in WEIGHTS.items()
            }
            total = sum(weights.values())
            weights = {k: v / total for k, v in weights.items()}
            # 30% 为学生群体，价格更敏感
            budget = 1.25 if random.random() < 0.30 else 1.0
            ConsumerAgent(self, weights, budget)

        # 供各智能体共享的“本轮指标”
        self.round_metrics: dict[str, dict[str, float]] = {}
        self.round_means: dict[str, float] = {}

    def _perturb(self) -> dict[str, dict[str, float]]:
        tech = [a for a in self.agents_by_type[TechnologyAgent]][0]
        supply = [a for a in self.agents_by_type[SupplyChainAgent]][0]
        competitors = [a for a in self.agents_by_type[CompetitorAgent]]
        cost_factor, availability = supply.shock()
        power_drift, func_drift = tech.drift()

        perturbed = {}
        for name, base in self.plan_baseline.items():
            m = dict(base)
            m["成本"] = max(0.0, min(1.0, m["成本"] / max(cost_factor, 0.5)))
            m["功耗续航"] = max(0.0, min(1.0, m["功耗续航"] * power_drift))
            m["功能实用性"] = max(0.0, min(1.0, m["功能实用性"] * func_drift))
            m["量产可行性"] = max(0.0, min(1.0, m["量产可行性"] * availability))
            # 竞品挤压：取三条价格带中最强的一条作为参照
            pressure = max(c.pressure(m) for c in competitors)
            for k in ("功能实用性", "成本"):
                m[k] = max(0.0, min(1.0, m[k] * pressure))
            perturbed[name] = m
        return perturbed

    def step(self) -> None:
        self.round_metrics = self._perturb()
        consumers = [a for a in self.agents_by_type[ConsumerAgent]]
        totals = {name: 0.0 for name in self.round_metrics}
        for agent in consumers:
            for name, metrics in self.round_metrics.items():
                totals[name] += agent.score(metrics)
        self.round_means = {name: total / len(consumers) for name, total in totals.items()}
        self.history.append(dict(self.round_means))


def summarise(history: list[dict[str, float]]) -> dict:
    import statistics as st

    names = list(history[0].keys())
    out = {}
    for name in names:
        series = sorted(row[name] for row in history)
        n = len(series)
        out[name] = {
            "均值": round(st.mean(series), 2),
            "标准差": round(st.pstdev(series), 2),
            "P5": round(series[int(n * 0.05)], 2),
            "P95": round(series[int(n * 0.95)], 2),
            "最小值": round(series[0], 2),
            "最大值": round(series[-1], 2),
        }
    wins = {name: 0 for name in names}
    for row in history:
        wins[max(row, key=row.get)] += 1
    for name in names:
        out[name]["胜率"] = round(wins[name] / len(history) * 100, 1)

    # 各维度均值（用于雷达图）
    dims = list(WEIGHTS)
    radar = {}
    for name, base in PLANS.items():
        radar[name] = {d: round(base[d] * 100, 1) for d in dims}
    return {"指标统计": out, "雷达": radar, "维度": dims}


def sensitivity(rounds: int, consumers: int, seed: int) -> dict:
    """敏感性分析：方案二把 0.96 寸屏换成 1.54 寸屏（BOM +8 元，显示体验 +）。"""
    variant = {k: dict(v) for k, v in PLANS.items()}
    variant["方案二·均衡全能"]["成本"] = 0.72   # 55 元 -> 63 元，价格匹配度下降
    variant["方案二·均衡全能"]["功能实用性"] = 0.96

    def run(plans: dict) -> dict:
        model = MarketModel(plans, n_consumers=consumers, seed=seed)
        model.run_for(rounds)
        return summarise(model.history)["指标统计"]

    base = run(PLANS)["方案二·均衡全能"]
    alt = run(variant)["方案二·均衡全能"]
    return {
        "0.96寸屏得分": base["均值"],
        "1.54寸屏得分": alt["均值"],
        "分值变化": round(alt["均值"] - base["均值"], 2),
        "变化率": f"{(alt['均值'] - base['均值']) / base['均值'] * 100:.2f}%",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="ABM 三方案推演")
    ap.add_argument("--rounds", type=int, default=1000)
    ap.add_argument("--consumers", type=int, default=500)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    RESULTS.mkdir(parents=True, exist_ok=True)

    model = MarketModel(PLANS, n_consumers=args.consumers, seed=args.seed)
    model.run_for(args.rounds)

    summary = summarise(model.history)
    summary["设置"] = {
        "仿真轮次": args.rounds,
        "消费者智能体数量": args.consumers,
        "随机种子": args.seed,
        "指标权重": WEIGHTS,
    }
    summary["敏感性分析"] = sensitivity(args.rounds, args.consumers, args.seed)
    summary["方案指标基线"] = PLANS

    (RESULTS / "abm_results.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    import csv

    with (RESULTS / "abm_scores.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        names = list(PLANS)
        writer.writerow(["轮次"] + names)
        for i, row in enumerate(model.history, 1):
            writer.writerow([i] + [round(row[n], 3) for n in names])

    print(f"仿真完成：{args.rounds} 轮 × {args.consumers} 消费者（seed={args.seed}）")
    for name, stat in summary["指标统计"].items():
        print(f"  {name}: 均值 {stat['均值']} ± {stat['标准差']}  "
              f"[P5 {stat['P5']}, P95 {stat['P95']}]  胜率 {stat['胜率']}%")
    print("敏感性分析（方案二换 1.54 寸屏）：", summary["敏感性分析"])


if __name__ == "__main__":
    main()
