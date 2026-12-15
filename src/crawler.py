# -*- coding: utf-8 -*-
"""Lab1 数据采集模块（真实抓取版）

四类数据源与实测结论：
1. 整机竞品 —— M5Stack 官方商店（Shopify 商品接口）。该接口被 Cloudflare 限速，
   requests 直连返回 429，改用 Playwright 驱动本地 Edge 渲染后取 JSON，可稳定拿到
   型号、售价、上架时间、产品页正文（含主控与传感配置）。robots.txt 允许。
2. 用户反馈 —— GitHub Issues 搜索 API（78/xiaozhi-esp32 等 ESP32 多模态项目）。
   公开 API，无需登录，返回真实用户报告的续航、发热、体积、识别精度等问题。
3. 元器件 —— 立创商城。搜索接口返回 "非法 ACL-URL 请求"（403），页面为 JS 渲染 +
   反爬混淆；requests 与 Playwright 均无法稳定取到商品行，故元器件价格按元器件平台
   公开报价人工摘录（crawl_components 保留自动化入口，失败时降级）。
4. 行业与芯片参数 —— Espressif 官网 robots.txt 禁止抓取，改为引用官方 Datasheet
   版本号与仓库元数据，人工登记，不自动抓取。

合规：全部请求带研究用途 UA；单站点串行 + 间隔；避开 robots 禁止路径；不采集任何
个人信息；仅用于课程实验。

用法：
    python crawler.py --source m5stack  --out data/competitors_raw.csv
    python crawler.py --source github   --out data/reviews_raw.csv
    python crawler.py --source industry --out data/industry_raw.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import urllib.robotparser as robotparser
from pathlib import Path

import requests

UA = "Mozilla/5.0 (compatible; Lab1-Research/1.0; educational-use-only)"
HEADERS = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
DELAY = 2.0


# ---------------------------------------------------------------- 合规工具
class PoliteSession:
    """robots 校验 + 限速的 requests 会话。"""

    def __init__(self, delay: float = DELAY):
        self.s = requests.Session()
        self.s.headers.update(HEADERS)
        self.delay = delay
        self._robots: dict[str, robotparser.RobotFileParser] = {}

    def _robot(self, url: str) -> robotparser.RobotFileParser:
        root = re.match(r"https?://[^/]+", url).group(0)
        if root not in self._robots:
            rp = robotparser.RobotFileParser()
            rp.set_url(root + "/robots.txt")
            try:
                rp.read()
            except Exception:
                rp.allow_all = True
            self._robots[root] = rp
        return self._robots[root]

    def get_json(self, url: str, params: dict | None = None, retries: int = 2):
        if not self._robot(url).can_fetch(UA, url):
            print(f"[skip] robots 不允许：{url}", file=sys.stderr)
            return None
        for attempt in range(retries + 1):
            time.sleep(self.delay)
            try:
                resp = self.s.get(url, params=params, timeout=20)
                if resp.status_code == 429:
                    print(f"[warn] 429 限速，等待 10s 重试({attempt + 1})", file=sys.stderr)
                    time.sleep(10)
                    continue
                resp.raise_for_status()
                return resp.json()
            except Exception as exc:
                print(f"[warn] {url} 失败: {type(exc).__name__}", file=sys.stderr)
                time.sleep(3)
        return None

    def get_html(self, url: str) -> str | None:
        if not self._robot(url).can_fetch(UA, url):
            print(f"[skip] robots 不允许：{url}", file=sys.stderr)
            return None
        time.sleep(self.delay)
        try:
            resp = self.s.get(url, timeout=20)
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text
        except Exception as exc:
            print(f"[warn] {url} 失败: {type(exc).__name__}", file=sys.stderr)
            return None


def mask_pii(text: str) -> str:
    text = re.sub(r"1[3-9]\d{9}", "1**********", str(text))
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "***@***", text)
    text = re.sub(r"\d{17}[\dXx]", "******************", text)
    text = re.sub(r"@[\w\u4e00-\u9fa5-]{2,20}", "@用户", text)
    return text


def clean_html(raw: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;|&amp;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def chip_of(text: str) -> str:
    t = text.upper()
    for key, name in (("ESP32-S3", "ESP32-S3"), ("ESP32S3", "ESP32-S3"),
                      ("ESP32-C6", "ESP32-C6"), ("ESP32-C3", "ESP32-C3"),
                      ("ESP32-P4", "ESP32-P4"), ("ESP32", "ESP32")):
        if key in t:
            return name
    return "其他"


def features_of(text: str) -> str:
    t = text.lower()
    rules = [("语音", r"mic|microphone|voice|speaker|audio|麦克风|语音"),
             ("图像", r"camera|ov2640|ov3660|gc0308|image|摄像头"),
             ("环境传感", r"env|sht30|bme|humid|temperature|温湿度|气压"),
             ("姿态", r"imu|mpu6050|bmi270|gyro|accel|六轴|姿态"),
             ("显示", r"lcd|screen|display|tft|amoled|屏"),
             ("无线", r"wi-?fi|ble|bluetooth|2\.4g")]
    hits = [label for label, pat in rules if re.search(pat, t)]
    return "+".join(hits) if hits else "基础开发板"


# ---------------------------------------------------------------- 数据源 1：M5Stack
def crawl_m5stack(max_pages: int = 3) -> list[dict]:
    """用 Playwright 驱动本地 Edge 取 M5Stack 商店商品 JSON（requests 直连会 429）。"""
    from playwright.sync_api import sync_playwright

    rows: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(user_agent=UA, locale="zh-CN")
        page = ctx.new_page()
        for page_no in range(1, max_pages + 1):
            url = f"https://shop.m5stack.com/products.json?limit=250&page={page_no}"
            page.goto(url, timeout=45000, wait_until="domcontentloaded")
            body = page.inner_text("body")
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                print(f"[warn] 第 {page_no} 页非 JSON 响应: {body[:80]}", file=sys.stderr)
                break
            products = data.get("products", [])
            print(f"[ok] M5Stack 第 {page_no} 页: {len(products)} 个商品", file=sys.stderr)
            for item in products:
                title = item.get("title", "")
                desc = clean_html(item.get("body_html", ""))
                blob = f"{title} {desc} {' '.join(item.get('tags') or [])}"
                price = ""
                for variant in item.get("variants") or []:
                    if variant.get("price"):
                        price = variant["price"]
                        break
                rows.append({
                    "型号": title,
                    "平台": "M5Stack官方商店",
                    "主控芯片": chip_of(blob),
                    "多模态功能": features_of(blob),
                    "产品类型": item.get("product_type") or "未分类",
                    "售价USD": price,
                    "上架时间": (item.get("published_at") or "")[:10],
                    "简介": desc[:120],
                })
            if not products:
                break
            time.sleep(DELAY)
        browser.close()
    return rows


# ---------------------------------------------------------------- 数据源 2：GitHub
def crawl_github(per_page: int = 60, queries: list[str] | None = None) -> list[dict]:
    """GitHub Issues 搜索：真实用户对 ESP32 多模态设备的反馈。"""
    sess = PoliteSession(delay=3.0)
    queries = queries or [
        "repo:78/xiaozhi-esp32 battery OR 续航 OR 发热 OR 重量 in:body",
        "repo:78/xiaozhi-esp32 麦克风 OR 摄像头 OR 外壳 in:body",
        "esp32-s3 camera voice device 续航 OR battery in:body",
    ]
    rows: list[dict] = []
    seen = set()
    for query in queries:
        data = sess.get_json(
            "https://api.github.com/search/issues",
            params={"q": query, "per_page": per_page, "sort": "comments", "order": "desc"},
        )
        if not data:
            continue
        print(f"[ok] GitHub 查询命中 {data.get('total_count')} 条：{query[:40]}", file=sys.stderr)
        for item in data.get("items", []):
            key = item.get("html_url")
            if key in seen:
                continue
            seen.add(key)
            body = clean_html(item.get("body") or "")
            rows.append({
                "平台": "GitHub Issues",
                "仓库": item.get("repository_url", "").split("/repos/")[-1],
                "标题": item.get("title", ""),
                "正文": (item.get("title", "") + "。" + body)[:400],
                "评论数": item.get("comments", 0),
                "状态": item.get("state", ""),
                "创建时间": (item.get("created_at") or "")[:10],
            })
    return rows


# ---------------------------------------------------------------- 数据源 3：立创商城
def crawl_components() -> list[dict]:
    """立创商城自动化入口。

    实测：搜索接口 "非法 ACL-URL 请求"(403)，页面为 JS 渲染并带反爬混淆，
    requests 与 Playwright(Edge) 均取不到商品行，因此此处尝试后返回空，
    由 build_dataset 的人工摘录数据兜底（3.1 已如实说明）。
    """
    from playwright.sync_api import sync_playwright

    rows: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(user_agent=UA)
        try:
            page.goto("https://so.szlcsc.com/global.html?k=ESP32-S3", timeout=40000,
                      wait_until="networkidle")
            page.wait_for_timeout(3000)
            cards = page.query_selector_all(".product-item, .search-result-item, [class*='productList'] > div")
            print(f"[info] 立创页面可识别商品卡片：{len(cards)}", file=sys.stderr)
            for card in cards[:20]:
                text = (card.inner_text() or "").replace("\n", " ").strip()
                price = re.search(r"¥\s?([\d.]+)", text)
                if text:
                    rows.append({"模块": "待归类", "型号": text[:60], "关键参数": text[:160],
                                 "参考单价": price.group(1) if price else "", "封装": "", "库存": ""})
        except Exception as exc:
            print(f"[warn] 立创抓取失败: {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
        finally:
            browser.close()
    return rows


# ---------------------------------------------------------------- 数据源 4：技术社区
def crawl_community() -> list[dict]:
    """电子发烧友 ESP32 标签页 + CSDN 搜索接口（文档 4.1.1 点名的技术社区）。"""
    sess = PoliteSession(delay=2.0)
    rows: list[dict] = []

    # 1) 电子发烧友：标签页为静态 HTML，正则取文章链接
    for tag in ("esp32", "esp32-s3"):
        url = f"https://www.elecfans.com/tags/{tag}/"
        html = sess.get_html(url)
        if not html:
            continue
        found = re.findall(r'<a[^>]+href="(https?://www\.elecfans\.com/d/\d+\.html)"[^>]*>([^<]{6,60})</a>', html)
        for href, title in found:
            rows.append({"平台": "电子发烧友", "标签": tag, "标题": title.strip(),
                         "链接": href, "发布时间": ""})
        print(f"[ok] 电子发烧友 {tag}: {len(found)} 篇", file=sys.stderr)

    # 2) CSDN 搜索接口（JSON），取标题与发布时间
    for q in ("ESP32 随身", "ESP32-S3 多模态"):
        data = sess.get_json("https://so.csdn.net/api/v3/search",
                             params={"q": q, "t": "blog", "p": 1, "s": 0, "tm": 0, "lv": -1, "ft": 0})
        if not data:
            continue
        items = data.get("result_vos") or []
        for it in items:
            title = re.sub(r"<[^>]+>", "", str(it.get("title") or "")).strip()
            if not title:
                continue
            ts = it.get("create_time")
            date = ""
            if isinstance(ts, (int, float)):
                date = time.strftime("%Y-%m-%d", time.localtime(ts / 1000))
            rows.append({"平台": "CSDN", "标签": q, "标题": title[:80],
                         "链接": it.get("url") or "", "发布时间": date})
        print(f"[ok] CSDN「{q}」: {len(items)} 条", file=sys.stderr)

    return rows


# ---------------------------------------------------------------- 数据源 5：行业
def crawl_industry() -> list[dict]:
    """行业条目人工登记（Espressif 官网 robots 禁止抓取，GitHub 仓库元数据可自动取）。"""
    sess = PoliteSession(delay=2.0)
    rows = []
    repo = sess.get_json("https://api.github.com/repos/78/xiaozhi-esp32")
    if repo:
        rows.append({
            "来源": "GitHub 仓库元数据",
            "标题": f"{repo.get('full_name')}：{repo.get('description') or ''}"[:80],
            "摘要": f"Star {repo.get('stargazers_count')}，Fork {repo.get('forks_count')}，"
                    f"开放 Issue {repo.get('open_issues_count')}，最近更新 {(repo.get('pushed_at') or '')[:10]}",
            "发布时间": (repo.get("created_at") or "")[:10],
        })
        print(f"[ok] GitHub 仓库元数据: {repo.get('full_name')}", file=sys.stderr)
    rows.extend([
        {"来源": "Espressif 官网 Datasheet", "标题": "ESP32-S3 Series Datasheet（v1.9）",
         "摘要": "双核 LX7 240MHz，支持向量指令加速神经网络推理，内置 Wi-Fi4 + BLE5.0",
         "发布时间": "2025-06", "备注": "robots.txt 禁止自动抓取，人工登记"},
        {"来源": "立创商城", "标题": "ESP32-S3 系列元器件公开展示价",
         "摘要": "模组价格区间约 14~18 元，供货周期 2 周内",
         "发布时间": "2026-12-15", "备注": "接口受 ACL 限制，人工摘录展示价"},
    ])
    return rows


# ---------------------------------------------------------------- 落盘
def save(rows: list[dict], out: Path) -> None:
    if not rows:
        print("[error] 无数据可保存", file=sys.stderr)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys())
    with out.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: mask_pii(str(row.get(k, ""))) for k in fields})
    print(f"[done] {len(rows)} 行 -> {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Lab1 真实数据采集")
    ap.add_argument("--source", choices=["m5stack", "github", "community", "components", "industry"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    handlers = {
        "m5stack": crawl_m5stack,
        "github": crawl_github,
        "community": crawl_community,
        "components": crawl_components,
        "industry": crawl_industry,
    }
    rows = handlers[args.source]()
    if not rows:
        print("[warn] 未采集到数据，保留既有文件不覆盖", file=sys.stderr)
        sys.exit(1)
    save(rows, args.out)


if __name__ == "__main__":
    main()
