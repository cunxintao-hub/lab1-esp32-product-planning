# -*- coding: utf-8 -*-
"""数据清洗与统计分析（真实抓取版，对应实验文档 4.1.1~4.1.3）

输入（由 crawler.py 真实抓取）：
  data/competitors_raw.csv  M5Stack 官方商店 695 个商品
  data/reviews_raw.csv      GitHub Issues 175 条用户反馈
  data/components_raw.csv   元器件公开报价（立创商城展示价人工摘录）
  data/industry_raw.csv     行业与芯片参数条目

清洗规则：
1. 竞品：剔除 Unit/HAT/Base/Accessory 等配件，只保留整机（Core/ATOM/Kit/Cardputer 等）；
   剔除主控无法识别的商品；售价 USD 按 7.2 折算为人民币；按型号去重。
2. 评论：正则脱敏；关键词归类为需求/痛点两类；按评论数排序取代表帖。
3. 元器件：单位统一为元，按模块汇总 BOM。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RATE = 7.2  # 2026-12 美元兑人民币折算率，用于价格分档

# 整机关键词与配件排除词
DEVICE_HINT = r"kit|dev kit|core|atom|cardputer|stick|watch|camera|chatbot|station|tab|panel|console"
ACCESSORY_HINT = r"cable|connector|adapter|bracket|screw|case only|antenna|hat|unit|base|grove|servo|motor|fan|holder|stand|sticker|screen protector|repair kit|pin header|battery|charger|power bank"

FEATURE_RULES = {
    "语音": r"语音|麦克风|mic|microphone|voice|speaker|audio",
    "图像": r"图像|摄像头|camera|ov2640|ov3660|image",
    "环境传感": r"环境传感|温湿度|气压|humid|temperature|sht30|bme",
    "姿态传感": r"姿态|imu|mpu6050|bmi270|gyro|accel",
    "显示": r"显示|屏|lcd|screen|display|tft|amoled",
    "无线": r"无线|wi-?fi|ble|bluetooth",
}

PAIN_RULES = {
    "续航短": r"续航|电池|没电|battery|charge|电量|耗电",
    "体积重量大": r"太重|体积|尺寸偏大|笨重|偏重|size|weight|too big|heavy",
    "散热差": r"发热|发烫|散热|过热|temperature high|overheat|hot",
    "识别精度低": r"识别|准确率|噪声|噪音|收音|误识别|accuracy|noise|wake word|唤醒",
    "无标准外壳": r"外壳|亚克力|开孔|装配|结构|cae|enclosure|case|外壳尺寸",
    "功能单一": r"功能少|单一|不支持|缺少功能|feature request|only support",
    "价格偏高": r"价格|太贵|成本|price|expensive|cost",
    "接口/兼容问题": r"接口|引脚|接线|兼容|驱动|固件|不兼容|pin|compatib|driver|flash",
}

NEED_RULES = {
    "轻量化便携": r"随身|便携|口袋|挂绳|轻|portable|wearable|pocket|compact",
    "长续航": r"续航|电池|battery|low power|低功耗|省电",
    "多模态功能": r"语音|摄像|识别|多模态|sensor|camera|voice|multimodal",
    "开源可二次开发": r"开源|二次开发|自定义|扩展|open source|diy|extend|github",
    "外观简约耐磨": r"外观|颜值|设计|磨砂|简约|design|appearance|look",
}


def classify(text: str, rules: dict[str, str]) -> list[str]:
    return [label for label, pattern in rules.items() if re.search(pattern, str(text), re.I)]


def clean_competitors() -> tuple[pd.DataFrame, dict]:
    raw = pd.read_csv(DATA / "competitors_raw.csv", encoding="utf-8-sig")
    raw["售价USD"] = pd.to_numeric(raw["售价USD"], errors="coerce")
    raw_rows = len(raw)

    df = raw.dropna(subset=["售价USD"]).copy()
    dropped_price = raw_rows - len(df)

    low = df["型号"].str.lower()
    is_device = low.str.contains(DEVICE_HINT, regex=True)
    is_accessory = low.str.contains(ACCESSORY_HINT, regex=True)
    df = df[is_device & (~is_accessory)].copy()
    dropped_accessory = raw_rows - dropped_price - len(df)

    df = df[df["主控芯片"].isin(["ESP32-S3", "ESP32", "ESP32-C3", "ESP32-C6", "ESP32-P4"])].copy()
    dropped_chip = raw_rows - dropped_price - dropped_accessory - len(df)

    df = df[df["售价USD"].between(5, 400)].copy()
    df["售价元"] = (df["售价USD"] * RATE).round(1)
    df = df.drop_duplicates(subset=["型号"]).reset_index(drop=True)

    for label, pattern in FEATURE_RULES.items():
        df[f"功能_{label}"] = df["多模态功能"].str.contains(pattern, regex=True, case=False).astype(int)
    df["功能数"] = df[[f"功能_{c}" for c in FEATURE_RULES]].sum(axis=1)

    df = df.sort_values("上架时间", ascending=False).reset_index(drop=True)
    df.to_csv(DATA / "competitors_clean.csv", index=False, encoding="utf-8-sig")

    stats = {
        "原始商品数": raw_rows,
        "剔除_无价格": dropped_price,
        "剔除_配件与耗材": dropped_accessory,
        "剔除_非ESP32主控": dropped_chip,
        "剔除_价格异常": int(raw_rows - dropped_accessory - dropped_price - dropped_chip - len(df)),
        "去重后整机样本": len(df),
        "汇率": RATE,
    }
    return df, stats


def clean_reviews() -> tuple[pd.DataFrame, list, list, dict]:
    raw = pd.read_csv(DATA / "reviews_raw.csv", encoding="utf-8-sig")

    def mask(text: str) -> str:
        text = re.sub(r"1[3-9]\d{9}", "1**********", str(text))
        text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "***@***", text)
        return text

    raw["正文"] = raw["正文"].map(mask)
    masked_hits = int((raw["正文"].str.contains(r"\*\*\*@|\*{6,}", regex=True)).sum())
    raw["需求标签"] = raw["正文"].map(lambda t: ",".join(classify(t, NEED_RULES)))
    raw["痛点标签"] = raw["正文"].map(lambda t: ",".join(classify(t, PAIN_RULES)))
    raw["标签数"] = raw["需求标签"].str.count(",") + raw["痛点标签"].str.count(",") + 2
    raw.to_csv(DATA / "reviews_clean.csv", index=False, encoding="utf-8-sig")

    pain: dict[str, int] = {}
    need: dict[str, int] = {}
    for tags in raw["痛点标签"]:
        for t in filter(None, str(tags).split(",")):
            pain[t] = pain.get(t, 0) + 1
    for tags in raw["需求标签"]:
        for t in filter(None, str(tags).split(",")):
            need[t] = need.get(t, 0) + 1

    top_posts = (raw.sort_values("评论数", ascending=False)
                 .head(6)[["标题", "正文", "评论数", "创建时间", "仓库"]].to_dict("records"))
    stats = {
        "评论总数": len(raw),
        "脱敏命中": masked_hits,
        "仓库分布": raw["仓库"].value_counts().head(5).to_dict(),
        "状态分布": raw["状态"].value_counts().to_dict(),
        "平均评论数": round(float(raw["评论数"].mean()), 1),
    }
    return raw, sorted(pain.items(), key=lambda x: -x[1]), sorted(need.items(), key=lambda x: -x[1]), stats, top_posts


def main() -> None:
    df, clean_stats = clean_competitors()
    reviews, top_pain, top_need, review_stats, top_posts = clean_reviews()

    # 价格分档（人民币）
    bins = [(0, 100, "入门级(≤100元)"), (100, 250, "中端(100~250元)"), (250, 10**6, "高端(>250元)")]
    tiers = []
    for low, high, label in bins:
        sub = df[(df["售价元"] > low) & (df["售价元"] <= high)]
        tiers.append({
            "档位": label,
            "数量": int(len(sub)),
            "占比": round(len(sub) / len(df) * 100, 1),
            "均价": round(float(sub["售价元"].mean()), 1) if len(sub) else 0.0,
            "代表型号": "、".join(sub.nlargest(3, "功能数")["型号"].tolist()),
        })

    chip_stats = []
    for chip, sub in df.groupby("主控芯片"):
        chip_stats.append({
            "主控芯片": chip,
            "产品数": int(len(sub)),
            "均价": round(float(sub["售价元"].mean()), 1),
            "平均功能数": round(float(sub["功能数"].mean()), 2),
        })
    chip_stats.sort(key=lambda x: -x["产品数"])

    feature_cover = {label: int(df[f"功能_{label}"].sum()) for label in FEATURE_RULES}
    feature_ratio = {k: round(v / len(df) * 100, 1) for k, v in feature_cover.items()}

    # 表3 样本：便携整机（排除台面/电子纸类），按功能密度与价格带挑代表机型
    portable = df[~df["型号"].str.contains(r"paper|tab|panel|station|e-ink|ink screen|printer|scale|tof|rfid",
                                           case=False, regex=True)]
    portable = portable[portable["功能数"] >= 3].sort_values("功能数", ascending=False)
    picks = []
    for _, row in portable.iterrows():
        if len(picks) >= 6:
            break
        if any(abs(row["售价元"] - p["售价元"]) / max(p["售价元"], 1) < 0.22 for p in picks):
            continue
        short = re.sub(r"^M5Stack\s*", "", str(row["型号"]))
        short = short if len(short) <= 26 else short[:26] + "…"
        picks.append({
            "型号": short,
            "主控芯片": row["主控芯片"],
            "多模态功能": row["多模态功能"],
            "售价USD": round(float(row["售价USD"]), 2),
            "售价元": row["售价元"],
            "上架时间": row["上架时间"],
            "功能数": int(row["功能数"]),
        })
    picks.sort(key=lambda x: x["售价元"])

    components = pd.read_csv(DATA / "components_raw.csv", encoding="utf-8-sig")
    bom_total = round(float(components["参考单价"].sum()), 1)

    analysis = {
        "清洗统计": clean_stats,
        "评论统计": review_stats,
        "价格总览": {
            "样本数": int(len(df)),
            "均价": round(float(df["售价元"].mean()), 1),
            "中位数": round(float(df["售价元"].median()), 1),
            "P25": round(float(df["售价元"].quantile(0.25)), 1),
            "P75": round(float(df["售价元"].quantile(0.75)), 1),
            "最低": round(float(df["售价元"].min()), 1),
            "最高": round(float(df["售价元"].max()), 1),
            "百元内占比": round(float((df["售价元"] <= 100).mean() * 100), 1),
        },
        "价格分档": tiers,
        "主控芯片统计": chip_stats,
        "功能覆盖": feature_cover,
        "功能覆盖率": feature_ratio,
        "痛点Top": top_pain,
        "需求Top": top_need,
        "代表帖": top_posts,
        "代表机型": picks,
        "BOM合计": bom_total,
    }
    (DATA / "analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")

    print("清洗：", clean_stats)
    print("价格分档：", [(t["档位"], t["数量"], t["均价"]) for t in tiers])
    print("芯片：", [(c["主控芯片"], c["产品数"], c["均价"]) for c in chip_stats])
    print("功能覆盖率：", feature_ratio)
    print("痛点Top：", top_pain[:6])
    print("需求Top：", top_need[:5])
    print("评论统计：", review_stats)
    print("BOM：", bom_total, "元")
    print("代表机型：", [(p["型号"][:24], p["售价元"]) for p in picks])


if __name__ == "__main__":
    main()
