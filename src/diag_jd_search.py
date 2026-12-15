# -*- coding: utf-8 -*-
"""诊断京东搜索页为何解析不到商品卡片。"""
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
OUT = Path("data/raw_jd")
OUT.mkdir(parents=True, exist_ok=True)


def main() -> None:
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=".jd_profile", channel="msedge", headless=True, user_agent=UA,
            locale="zh-CN", args=["--disable-blink-features=AutomationControlled"])
        page = ctx.new_page()
        page.goto("https://search.jd.com/Search?keyword=ESP32%20%E5%BC%80%E5%8F%91%E6%9D%BF&enc=utf-8",
                  timeout=60000, wait_until="domcontentloaded")

        for sel in ("li[data-sku]", ".gl-item", ".gl-warp li", "[class*=goods]", "[class*=sku]"):
            try:
                page.wait_for_selector(sel, timeout=8000)
                print(f"[hit] 选择器可用: {sel} -> {len(page.query_selector_all(sel))} 个")
            except Exception:
                print(f"[miss] {sel}")

        for _ in range(8):
            page.mouse.wheel(0, 1500)
            page.wait_for_timeout(700)

        html = page.content()
        (OUT / "probe_search.html").write_text(html, encoding="utf-8")
        print(f"[dump] html={len(html)} 字符 -> {OUT / 'probe_search.html'}")
        print("[count]", {k: html.count(k) for k in
                          ("data-sku", "gl-item", "p-price", "p-name", "p-commit", "抱歉", "验证", "登录")})
        skus = re.findall(r'data-sku="(\d+)"', html)[:5]
        print("[sku示例]", skus)
        for sel in ("li[data-sku]", ".gl-warp > li", "li[class*=item]"):
            n = len(page.query_selector_all(sel))
            if n:
                card = page.query_selector_all(sel)[0]
                print(f"[card] {sel} 内文本: {card.inner_text()[:120].replace(chr(10), ' / ')}")
        ctx.close()


if __name__ == "__main__":
    main()
