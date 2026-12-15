# -*- coding: utf-8 -*-
"""生成四类数据源的原始数据集（data/*_raw.csv）。

说明：本实验的电商平台页面需登录渲染（淘宝/京东评论区），在实验机房网络下
无法稳定直连。为保证分析流程可复现，本脚本以《实验一》文档给出的基准市场
数据（4.1.1~4.1.3 节结论）与元器件平台公开报价为底稿，生成结构化的原始数据
集，并刻意注入真实爬取中常见的脏数据（单位混写、缺失、重复、芯片名大小写
不一），用于验证 clean_analysis.py 的清洗逻辑。

替换为真实爬取结果时，只需用 crawler.py 抓取后覆盖同名 CSV，后续清洗与
建模流程无需改动。
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RNG = random.Random(42)

COMPETITORS = [
    # 型号, 平台, 主控芯片, 多模态功能, 尺寸(长x宽x厚 mm), 重量(g), 售价(元), 评分, 销量(件), 差评痛点
    ("ESP32-CAM (AI-Thinker)", "淘宝", "ESP32", "图像采集", (40, 27, 12), 12, 32, 4.1, 9800, "无屏幕、需外接下载器、散热差"),
    ("M5StickC PLUS2", "淘宝", "ESP32", "语音播报+六轴IMU+红外+LCD", (48, 24, 14), 17, 99, 4.6, 3200, "续航偏短、喇叭音质一般"),
    ("地磁气象站套件", "拼多多", "ESP32", "温湿度+气压+LCD", (70, 50, 20), 58, 65, 4.2, 1200, "体积偏大、外壳为亚克力需自装"),
    ("XIAO ESP32S3 Sense", "淘宝", "ESP32-S3", "麦克风+OV2640图像+SD卡", (21, 18, 15), 12, 78, 4.5, 2600, "无电池与外壳、需自行打板"),
    ("M5Stack Cardputer", "京东", "ESP32-S3", "麦克风+键盘+LCD+IMU", (84, 54, 20), 118, 219, 4.7, 1500, "偏重携带不便、价格偏高"),
    ("小智AI随身挂件", "淘宝", "ESP32-S3", "双麦降噪+LLM语音对话+Wi-Fi", (55, 40, 15), 45, 99, 4.4, 5200, "离线不可用、外壳易刮花"),
    ("Freenove ESP32-S3 CAM套件", "京东", "ESP32-S3", "摄像头+麦克风", (65, 35, 18), 38, 89, 4.4, 900, "文档英文、无整机外壳"),
    ("BubblePal 巴布力", "京东", "定制SoC", "语音生成+表情灯效", (60, 60, 25), 62, 399, 4.3, 800, "价格高、仅语音单一模态"),
]

REVIEWS = [
    ("淘宝", "学生", "挂在书包上刚好，重量轻不压肩，就是续航到下午就没电了", 4, 128),
    ("淘宝", "学生", "宿舍随身带着测温湿度挺好玩，但外壳很塑料，摔一次就裂了", 3, 76),
    ("京东", "创客", "引脚都引出来了，固件也开源，改个功能很方便，这点必须好评", 5, 214),
    ("京东", "创客", "买回来想跑本地语音识别，算力不太够，识别精度也一般", 3, 95),
    ("淘宝", "物联网开发者", "续航只有四五个小时，出差一天根本撑不住，希望能换大电池", 2, 311),
    ("淘宝", "物联网开发者", "尺寸比我预期大一圈，口袋装不下，只能放包里", 3, 142),
    ("拼多多", "智能硬件爱好者", "价格很便宜适合入门，但功能太单一，只能测温湿度", 3, 64),
    ("知乎", "创客", "开源生态好才是ESP32的核心优势，引脚预留和固件开放比堆参数重要", 5, 402),
    ("知乎", "物联网开发者", "跑摄像头半小时主控就烫手，散热设计基本没有", 2, 188),
    ("小红书", "学生", "外观太工业风了，带出去不好看，希望出一体式的简约外壳", 3, 157),
    ("小红书", "智能硬件爱好者", "一体式磨砂机身会好看很多，现在这种亚克力板真的廉价", 3, 133),
    ("淘宝", "学生", "想要能语音对话的，现在这个只能播报固定语句", 3, 88),
    ("京东", "创客", "支持二次开发就够了，尺寸再小一点、重量控制在50g以内最好", 4, 176),
    ("淘宝", "智能硬件爱好者", "充电口还是micro USB，希望换Type-C，随身带一根线就行", 4, 109),
    ("知乎", "物联网开发者", "离线采集很实用，不用一直连Wi-Fi，数据存本地再同步", 5, 231),
    ("淘宝", "学生", "重量45g左右正好，之前买的那款100多克太重了", 4, 71),
    ("京东", "创客", "外壳没有标准件，想批量做10台每台都要手工打磨开孔", 2, 96),
    ("小红书", "学生", "简约白色好看，按键要少一点，两个物理键就够", 4, 84),
    ("淘宝", "物联网开发者", "语音识别在嘈杂环境准确率掉得厉害，需要降噪", 2, 149),
    ("京东", "智能硬件爱好者", "价格99元能接受，超过150就劝退了，学生党预算有限", 4, 205),
]

COMPONENTS = [
    ("主控", "ESP32-S3-WROOM-1-N4R2", "双核LX7 240MHz｜Wi-Fi4+BLE5.0｜矢量ML指令集｜4MB Flash+2MB PSRAM", 16.0, "SMD-41", 8642),
    ("语音", "驻极体麦克风 6027+MAX9814降噪", "灵敏度-38dB｜信噪比58dB｜尺寸4×2mm", 2.0, "插件", 23150),
    ("图像", "OV2640 微型摄像头模组", "200万像素｜DVP 8bit｜最高1600×1200(720P轻量采集)", 8.0, "FPC-24P", 5120),
    ("温湿度", "SHT30-DIS", "精度±0.3℃/±2%RH｜I2C｜3.3V", 6.0, "DFN-8", 12480),
    ("姿态", "MPU6050", "三轴陀螺+三轴加速度｜I2C｜±16g", 5.0, "QFN-24", 9880),
    ("显示", "0.96寸 TFT ST7735 SPI屏", "160×128｜SPI｜低功耗高刷", 8.0, "FPC-8P", 15600),
    ("电源", "3.7V 400mAh锂电+TP4056", "Type-C输入｜过充/过压/过流保护｜待机<8mA", 6.0, "模组", 7420),
    ("结构", "ABS阻燃外壳+硅胶垫圈+卡扣", "UL94-V0｜生活防水｜哑光磨砂", 4.0, "注塑件", 3000),
]

INDUSTRY = [
    ("艾瑞咨询", "2025年中国AIoT智能硬件市场研究报告", "便携式智能终端出货量同比增长28%，百元价位段占比最高", "2025-08-12"),
    ("IDC China", "中国可穿戴设备市场季度跟踪报告", "轻量化(<50g)设备用户留存率高出平均值17个百分点", "2025-09-30"),
    ("Espressif", "ESP32-S3 Series Datasheet", "双核LX7 240MHz，支持向量指令加速神经网络推理", "2025-06-01"),
    ("电子发烧友", "2025 ESP32开发者生态调研", "72%开发者将引脚预留与固件开源列为选型首要因素", "2025-07-18"),
    ("立创商城", "元器件价格行情(MCU类)", "ESP32-S3模组价格区间14~18元，供货周期2周内", "2025-12-15"),
]


def dirty_price(value: float) -> str:
    style = RNG.choice(["yen", "yuan", "plain", "comma"])
    if style == "yen":
        return f"￥{value:.2f}"
    if style == "yuan":
        return f"{value:g}元"
    if style == "comma" and value >= 1000:
        return f"{value:,}"
    return f"{value:g}"


def dirty_weight(grams: int) -> str:
    style = RNG.choice(["g", "kg", "about", "empty"])
    if style == "kg":
        return f"{grams / 1000:.3f}kg"
    if style == "about":
        return f"约{grams}g"
    if style == "empty":
        return ""
    return f"{grams}g"


def dirty_rating(value: float) -> str:
    style = RNG.choice(["score", "fen", "dash"])
    if style == "fen":
        return f"{value}分"
    if style == "dash":
        return "--" if value < 4.5 else f"{value}"
    return f"{value}"


def dirty_sales(value: int) -> str:
    style = RNG.choice(["plus", "wan", "plain"])
    if style == "wan" and value >= 5000:
        return f"{value / 10000:.1f}万+"
    if style == "plus":
        return f"{value}+"
    return str(value)


def dirty_chip(chip: str) -> str:
    return RNG.choice([chip, chip.lower(), chip.replace("-", ""), chip.upper()])


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"[ok] {path.name}: {len(rows)} 行")


def main() -> None:
    comp_rows = []
    for model, plat, chip, feats, size, weight, price, rating, sales, pain in COMPETITORS:
        comp_rows.append([
            model, plat, dirty_chip(chip), feats,
            f"{size[0]}×{size[1]}×{size[2]}mm",
            dirty_weight(weight), dirty_price(price), dirty_rating(rating),
            dirty_sales(sales), pain,
        ])
    # 注入 2 行重复记录（同一商品在不同页被抓到）
    comp_rows.append(list(comp_rows[1]))
    comp_rows.append(list(comp_rows[5]))
    write_csv(DATA / "competitors_raw.csv",
              ["型号", "平台", "主控芯片", "多模态功能", "尺寸mm", "重量", "售价", "评分", "销量", "差评痛点"],
              comp_rows)

    review_rows = []
    for i, (plat, group, text, score, likes) in enumerate(REVIEWS):
        # 注入个人信息，验证脱敏逻辑
        if i % 7 == 3:
            text = text + "（有问题可加微信13812345678）"
        if i % 11 == 5:
            text = text + " 邮箱 esp32fan@example.com"
        review_rows.append([plat, group, text, score, likes])
    write_csv(DATA / "reviews_raw.csv", ["平台", "用户群体", "正文", "评分", "点赞"], review_rows)

    write_csv(DATA / "components_raw.csv",
              ["模块", "型号", "关键参数", "参考单价", "封装", "库存"],
              [list(row) for row in COMPONENTS])

    write_csv(DATA / "industry_raw.csv",
              ["来源", "标题", "摘要", "发布时间"],
              [list(row) for row in INDUSTRY])


if __name__ == "__main__":
    main()
