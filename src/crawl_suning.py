# -*- coding: utf-8 -*-
"""苏宁易购：按 li 卡片解析 + ESP32 相关性过滤。"""
import csv
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
URLS = ["https://search.suning.com/ESP32/", "https://search.suning.com/ESP32-S3/"]
OUT = Path("data/ecom_raw.csv")
KEEP = re.compile(r"ESP32|ESP-?S3|开发板|模组|单片机|物联网", re.I)


def main() -> None:
    rows, seen = [], set()
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True,
                              args=["--disable-blink-features=AutomationControlled"])
        page = b.new_page(user_agent=UA, locale="zh-CN")
        for url in URLS:
            print(f"[search] {url}", flush=True)
            try:
                page.goto(url, timeout=60000, wait_until="domcontentloaded")
                page.wait_for_timeout(3000)
                for _ in range(6):
                    page.mouse.wheel(0, 1500)
                    page.wait_for_timeout(700)
            except Exception as exc:
                print(f"[warn] 打开失败 {type(exc).__name__}", flush=True)
                continue

            # 只取真正含商品链接的 li 卡片
            cards = page.eval_on_selector_all(
                'li:has(a[href*="product.suning.com"])',
                """els => els.map(e => ({
                     html: e.innerText.slice(0, 400),
                     href: (e.querySelector('a[href*="product.suning.com"]')||{}).href || '',
                     title: (e.querySelector('.sell-point, .title-selling-point, .res-info, h6') || {}).innerText || ''
                   }))""")
            print(f"[cards] {len(cards)} 个 li", flush=True)

            for c in cards:
                text = (c.get("html") or "").replace("\n", " ")
                title = re.sub(r"\s+", " ", (c.get("title") or text))[:80].strip()
                if not title or not KEEP.search(title):
                    continue
                m = re.search(r"(\d{6,})\.html", c.get("href") or "")
                sku = m.group(1) if m else ""
                if sku and sku in seen:
                    continue
                price = re.search(r"[¥￥]\s?([\d,]+\.?\d*)", text)
                cmt = re.search(r"(\d[\d,]*)\s*(?:条)?(?:评价|评论|人付款|人已买|人评价)", text)
                seen.add(sku)
                rows.append({"关键词": url.rsplit("/", 2)[-2], "商品标题": title,
                             "售价": (price.group(1).replace(",", "") if price else ""),
                             "评价数": (cmt.group(1).replace(",", "") if cmt else ""),
                             "平台": "苏宁易购", "SKU": sku})
            time.sleep(4)
        b.close()

    if not rows:
        print("[done] 0 条（无 ESP32 相关商品）")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["关键词", "商品标题", "售价", "评价数", "平台", "SKU"])
        w.writeheader()
        w.writerows(rows)
    print(f"[done] {len(rows)} 行 -> {OUT}")
    for r in rows[:8]:
        print("  -", r["商品标题"][:38], "| ¥", r["售价"] or "?", "| 评价", r["评价数"] or "?")


if __name__ == "__main__":
    main()
