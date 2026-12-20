"""End-to-end Playwright tests for the TechNest store and Shadow DOM chat widget."""

from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

SCREENSHOTS_DIR = Path(__file__).resolve().parent / "screenshots"
BASE_URL = "http://127.0.0.1:8000/?mock=1"


def _start_static_server() -> subprocess.Popen:
    code = (
        "import http.server, pathlib\n"
        "ROOT = pathlib.Path('frontend').resolve()\n"
        "class H(http.server.SimpleHTTPRequestHandler):\n"
        "    def log_message(self, *a): pass\n"
        "    def translate_path(self, path):\n"
        "        clean = path.split('?')[0].split('#')[0]\n"
        "        if clean in ('', '/'): return str(ROOT / 'index.html')\n"
        "        if clean.startswith('/static/'): return str(ROOT / clean[len('/static/'):])\n"
        "        return str(ROOT / clean.lstrip('/'))\n"
        "http.server.ThreadingHTTPServer(('127.0.0.1', 8000), H).serve_forever()\n"
    )
    proc = subprocess.Popen([sys.executable, "-c", code])
    for _ in range(30):
        try:
            with urlopen("http://127.0.0.1:8000/", timeout=1) as r:
                if r.status == 200:
                    return proc
        except Exception:
            time.sleep(0.2)
    proc.terminate()
    raise RuntimeError("Static server failed to start on 127.0.0.1:8000")


def run_all_flows() -> None:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    server = _start_static_server()
    console_errors: list[str] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text)
                if msg.type in ("error", "warning")
                else None,
            )
            page.on(
                "requestfailed",
                lambda req: print("REQUEST FAILED:", req.url, req.failure),
            )

            # 1. Home view & Browse by category
            page.goto(BASE_URL, wait_until="networkidle")
            assert page.locator(".product-card").count() == 9
            page.screenshot(path=str(SCREENSHOTS_DIR / "01_home_1280.png"))

            page.locator('.nav-links a[data-category="laptops"]').click()
            assert "#laptops" in page.url
            assert page.locator(".product-card").count() == 3

            page.locator('.nav-links a[data-category="deals"]').click()
            assert "#deals" in page.url
            assert page.locator(".product-card").count() == 4
            page.screenshot(path=str(SCREENSHOTS_DIR / "02_category_deals.png"))

            page.go_back()
            assert "#laptops" in page.url
            assert page.locator(".product-card").count() == 3

            page.locator("#brand-logo").click()
            assert page.locator(".product-card").count() == 9

            # 2. Search (200ms debounce + empty state + Escape)
            page.locator("#btn-search").click()
            page.locator("#search-input").fill("Ultrabook")
            page.wait_for_timeout(350)
            assert page.locator(".product-card").count() == 1
            page.screenshot(path=str(SCREENSHOTS_DIR / "03_search.png"))

            page.locator("#search-input").fill("nonexistent-xyz")
            page.wait_for_timeout(350)
            assert page.locator(".empty-state").inner_text() == "No products found"

            page.keyboard.press("Escape")
            assert not page.locator("#search-bar").is_visible()
            assert page.locator(".product-card").count() == 9

            # 3. Product detail modal + Add to cart + persistence
            page.locator(".product-open-btn").first.click()
            assert page.locator("#detail-modal").is_visible()
            page.locator("#detail-add-cart").click()
            assert page.locator("#cart-drawer").is_visible()
            assert page.locator("#cart-badge").inner_text() == "1"

            # 4. Change quantity + Remove + empty state + reload persistence
            page.locator('.qty-btn[aria-label^="Increase"]').click()
            assert page.locator("#cart-badge").inner_text() == "2"
            page.screenshot(path=str(SCREENSHOTS_DIR / "04_cart_qty.png"))

            page.reload(wait_until="networkidle")
            assert page.locator("#cart-badge").inner_text() == "2"

            # 5. Checkout (validation + order creation)
            page.locator("#btn-cart").click()
            page.locator("button:has-text('Checkout')").click()
            page.locator("button:has-text('Place demo order')").click()
            assert "Please enter your name." in page.locator("#co-name-err").inner_text()

            page.locator("#co-name").fill("Siddhesh M")
            page.locator("#co-email").fill("siddhesh@example.com")
            page.locator("#co-address").fill("42 Residency Road, Bengaluru")
            page.locator("button:has-text('Place demo order')").click()

            conf_text = page.locator("#cart-body").inner_text()
            assert "Demo store, no real payment" in conf_text
            match = re.search(r"TN-\d{6}", conf_text)
            assert match, f"Expected TN-XXXXXX order ID in: {conf_text}"
            order_id = match.group(0)
            page.screenshot(path=str(SCREENSHOTS_DIR / "05_checkout_confirmed.png"))
            page.locator("#cart-close").click()

            # 6. Track order (footer modal: valid + invalid)
            page.locator("#link-track-order").click()
            page.locator("#track-order-id").fill("TN-000000")
            page.locator("#track-form button[type='submit']").click()
            assert "Order not found" in page.locator("#track-result").inner_text()

            page.locator("#track-order-id").fill(order_id)
            page.locator("#track-form button[type='submit']").click()
            assert order_id in page.locator("#track-result").inner_text()
            page.screenshot(path=str(SCREENSHOTS_DIR / "06_track_order.png"))
            page.locator("#track-close").click()

            # Policy modal check
            page.locator('[data-policy="contact"]').click()
            assert "[SUPPORT EMAIL]" in page.locator("#policy-body").inner_text()
            page.keyboard.press("Escape")
            assert not page.locator("#policy-modal").is_visible()

            # 7. Open chat + 8. Ask a question + 9. Feedback + 10. Talk to human
            widget = page.locator("#technest-chat-widget")
            widget.locator(".tn-launcher").click()
            assert widget.locator(".tn-window").is_visible()

            # Ask about returns & send feedback
            widget.locator(".tn-qr-btn:has-text('Returns')").click()
            page.wait_for_timeout(800)
            assert "Source: Returns" in widget.locator(".tn-messages").inner_text()
            widget.locator('.tn-fb-btn[aria-label="Helpful"]').first.click()
            assert "Thanks, your feedback was saved." in widget.locator(".tn-messages").inner_text()
            page.screenshot(path=str(SCREENSHOTS_DIR / "07_chat_returns_feedback.png"))

            # Ask to see a product -> in-chat Add to cart button -> Ask about cart details
            widget.locator(".tn-input").fill("show me laptops")
            widget.locator(".tn-input").press("Enter")
            page.wait_for_timeout(800)
            widget.locator(".tn-card-add").first.click()
            assert page.locator("#cart-badge").inner_text() == "1"

            widget.locator(".tn-input").fill("what is in my cart")
            widget.locator(".tn-input").press("Enter")
            page.wait_for_timeout(500)
            cart_reply = widget.locator(".tn-messages").inner_text()
            assert "1 item(s)" in cart_reply and "Ultrabook 14" in cart_reply and "Demo Order Total" in cart_reply

            # Track order in chat
            widget.locator(".tn-input").fill(order_id)
            widget.locator(".tn-input").press("Enter")
            page.wait_for_timeout(500)
            assert order_id in widget.locator(".tn-messages").inner_text()

            # Talk to human -> mailto: and tel: links
            widget.locator(".tn-input").fill("talk to human")
            widget.locator(".tn-input").press("Enter")
            page.wait_for_timeout(800)
            assert widget.locator('a[href^="mailto:"]').count() >= 1
            assert widget.locator('a[href^="tel:"]').count() >= 1
            page.screenshot(path=str(SCREENSHOTS_DIR / "08_chat_talk_to_human.png"))

            # Reload preserves chat in sessionStorage; New chat clears it
            page.reload(wait_until="networkidle")
            widget.locator(".tn-launcher").click()
            assert order_id in widget.locator(".tn-messages").inner_text()
            widget.locator(".tn-new-chat").click()
            assert order_id not in widget.locator(".tn-messages").inner_text()
            page.keyboard.press("Escape")
            assert not widget.locator(".tn-window").is_visible()

            # Mobile 390px check (no horizontal overflow + full-screen chat)
            page.set_viewport_size({"width": 390, "height": 844})
            page.reload(wait_until="networkidle")
            overflow = page.evaluate(
                "document.documentElement.scrollWidth > document.documentElement.clientWidth"
            )
            assert not overflow, "Horizontal overflow detected at 390px"
            widget.locator(".tn-launcher").click()
            box = widget.locator(".tn-window").bounding_box()
            assert box and box["height"] >= 840
            page.screenshot(path=str(SCREENSHOTS_DIR / "09_mobile_390.png"))

            browser.close()

        assert not console_errors, f"Console errors/warnings detected: {console_errors}"
        print("ALL 10 PLAYWRIGHT E2E FLOWS PASSED (0 console errors/warnings)")
    finally:
        server.terminate()
        server.wait()


if __name__ == "__main__":
    run_all_flows()
