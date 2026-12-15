# -*- coding: utf-8 -*-
"""检查 .jd_profile 里的京东登录态是否仍有效，并顺带测一次搜索页可访问性。"""
import time

from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def main() -> None:
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=".jd_profile", channel="msedge", headless=True,
            user_agent=UA, locale="zh-CN",
            args=["--disable-blink-features=AutomationControlled"])
        page = ctx.new_page()

        # 1) cookie 层面的证据：pt_key / thor 是否存在、何时过期
        jar = {c["name"]: c for c in ctx.cookies()}
        now = time.time()
        for k in ("pt_key", "pt_pin", "thor", "pinId", "pwdt_id"):
            c = jar.get(k)
            if not c:
                print(f"[cookie] {k:8s} 缺失")
                continue
            exp = c.get("expires", -1)
            if exp and exp > 0:
                left = (exp - now) / 3600
                state = "已过期" if exp < now else f"剩余 {left:.1f} 小时"
                print(f"[cookie] {k:8s} 存在，过期时间 {time.strftime('%Y-%m-%d %H:%M', time.localtime(exp))}（{state}）")
            else:
                print(f"[cookie] {k:8s} 存在，会话级（关闭浏览器即失效）")

        # 2) 页面层面的证据：访问“我的京东”，看是否被踢回登录页
        try:
            page.goto("https://home.jd.com/", timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            url, title, html = page.url, page.title(), page.content()
            print(f"[home] url={url[:80]}")
            print(f"[home] title={title[:40]}")
            logged = ("passport.jd.com" not in url) and any(
                s in html for s in ("我的订单", "退出登录", "我的京东", "nickname"))
            print(f"[home] 判定：{'已登录' if logged else '未登录/已过期'}")
        except Exception as exc:
            print(f"[home] 访问失败：{type(exc).__name__}")

        # 3) 搜索页是否可拿到商品卡片（headless + 反检测参数）
        try:
            page.goto("https://search.jd.com/Search?keyword=ESP32%20%E5%BC%80%E5%8F%91%E6%9D%BF&enc=utf-8",
                      timeout=45000, wait_until="domcontentloaded")
            page.wait_for_timeout(4000)
            cards = page.query_selector_all(".gl-item")
            print(f"[search] 页面标题={page.title()[:40]} | 商品卡片={len(cards)}")
            if cards:
                el = cards[0].query_selector(".p-name em")
                pr = cards[0].query_selector(".p-price i")
                cm = cards[0].query_selector(".p-commit strong")
                print("  样例:", (el.inner_text()[:30] if el else "?"),
                      "| 价", (pr.inner_text() if pr else "?"),
                      "| 评价", (cm.inner_text() if cm else "?"))
        except Exception as exc:
            print(f"[search] 访问失败：{type(exc).__name__}")

        ctx.close()


if __name__ == "__main__":
    main()
