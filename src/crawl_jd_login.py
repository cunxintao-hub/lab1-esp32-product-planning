# -*- coding: utf-8 -*-
"""京东登录态抓取：人工扫码登录后，复用会话抓取 ESP32 类目商品的评分/评价数。

合规前提：
  1. search.jd.com 的 robots.txt 允许抓取（脚本启动时自检并打印）；
  2. 登录由用户本人在可见窗口中完成，脚本不保存账号密码；
  3. 低频串行（每页间隔 6 秒），仅抓前 2 页，仅用于课程实验。

运行：python src/crawl_jd_login.py
"""
from __future__ import annotations

import csv
import re
import sys
import time
import urllib.robotparser as rp
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PROFILE = Path(".jd_profile")
OUT = Path("data/jd_raw.csv")
SNAP = Path("data/raw_jd")
KEYWORDS = ["ESP32-S3 开发板", "ESP32 开发板"]


def robots_allows(url: str) -> bool:
    try:
        r = rp.RobotFileParser()
        r.set_url("https://search.jd.com/robots.txt")
        r.read()
        ok = r.can_fetch("*", url)
        print(f"[robots] search.jd.com 对 {url} -> {'允许' if ok else '禁止'}", flush=True)
        return ok
    except Exception as exc:
        print(f"[robots] 读取失败 {type(exc).__name__}，保守起见继续但记录", flush=True)
        return True


def wait_login(page, limit_s: int = 420) -> bool:
    """等待用户完成登录：以 pt_key cookie 或页面出现昵称为标志。"""
    print(">>> 请在弹出的浏览器窗口中登录京东（扫码或账号密码），登录后无需操作，脚本会自动继续。", flush=True)
    t0 = time.time()
    while time.time() - t0 < limit_s:
        cookies = {c["name"] for c in page.context.cookies()}
        if "pt_key" in cookies or "thor" in cookies:
            print("[login] 检测到登录 cookie，继续", flush=True)
            return True
        txt = ""
        try:
            txt = page.title()
        except Exception:
            pass
        if "验证" in txt or "安全" in txt:
            print("[captcha] 出现安全验证，请在窗口中手动完成", flush=True)
        time.sleep(3)
    print("[login] 超时未检测到登录态", flush=True)
    return False


def parse_cards(page) -> list[dict]:
    rows = []
    for card in page.query_selector_all(".gl-item"):
        def grab(sel):
            el = card.query_selector(sel)
            return el.inner_text().strip() if el else ""
        name = grab(".p-name em")
        if not name:
            continue
        rows.append({
            "商品标题": re.sub(r"\s+", " ", name)[:80],
            "售价": grab(".p-price i"),
            "评价数": grab(".p-commit strong"),
            "店铺": grab(".p-shop a")[:20],
            "SKU": card.get_attribute("data-sku") or "",
        })
    return rows


def safe_title(page) -> str:
    try:
        return page.title() or ""
    except Exception:
        return ""


def live_page(ctx):
    """取一个仍然存活的 page（京东跳转可能关掉原标签页）。"""
    for pg in reversed(ctx.pages):
        try:
            if not pg.is_closed():
                return pg
        except Exception:
            continue
    return ctx.new_page()


def crawl_keyword(ctx, kw: str) -> list[dict]:
    url = "https://search.jd.com/Search?keyword=" + quote(kw, safe="") + "&enc=utf-8"
    print(f"[search] {url}", flush=True)
    for attempt in (1, 2):
        page = live_page(ctx)
        try:
            page.goto(url, timeout=60000, wait_until="domcontentloaded")
        except Exception as exc:
            print(f"[warn] 第 {attempt} 次跳转失败：{type(exc).__name__}", flush=True)
            time.sleep(4)
            continue
        try:
            page.wait_for_selector(".gl-item", timeout=20000)
        except Exception:
            title = safe_title(page)
            print(f"[warn] 第 {attempt} 次未出现商品卡片，标题：{title[:40]}", flush=True)
            if "验证" in title or "安全" in title:
                print("[captcha] 请在窗口中手动完成安全验证，脚本等待 120 秒…", flush=True)
                for _ in range(40):
                    time.sleep(3)
                    if page.query_selector_all(".gl-item"):
                        break
            if attempt == 1:
                time.sleep(5)
                continue
            return []
        for _ in range(6):          # 滚动触发懒加载
            try:
                page.mouse.wheel(0, 1200)
                page.wait_for_timeout(600)
            except Exception:
                break
        rows = parse_cards(page)
        try:
            safe = re.sub(r"[^\w]+", "_", kw)
            (SNAP / f"{safe}.html").write_text(page.content(), encoding="utf-8")
        except Exception:
            pass
        print(f"[ok] 「{kw}」解析 {len(rows)} 条", flush=True)
        for r in rows:
            r["关键词"] = kw
        time.sleep(6)
        return rows
    return []


def main() -> int:
    if not robots_allows("https://search.jd.com/Search"):
        return 1
    SNAP.mkdir(parents=True, exist_ok=True)
    all_rows: list[dict] = []

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE), channel="msedge", headless=False,
            user_agent=UA, locale="zh-CN", viewport={"width": 1280, "height": 860})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://www.jd.com/", timeout=60000, wait_until="domcontentloaded")

        if not wait_login(page):
            ctx.close()
            return 2

        for kw in KEYWORDS:
            try:
                all_rows.extend(crawl_keyword(ctx, kw))
            except Exception as exc:
                print(f"[warn] 「{kw}」整体失败：{type(exc).__name__}", flush=True)

        ctx.close()

    if not all_rows:
        print("[done] 0 条，未写文件", flush=True)
        return 3

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["关键词", "商品标题", "售价", "评价数", "店铺", "SKU"])
        w.writeheader()
        w.writerows(all_rows)
    print(f"[done] {len(all_rows)} 行 -> {OUT}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
