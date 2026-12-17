"""Optional browser checks. Build first, then run with Python Playwright and Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


def check_page(browser, origin, width):
    mobile = width < 500
    page = browser.new_page(
        viewport={"width": width, "height": 850},
        reduced_motion="reduce" if mobile else "no-preference",
        permissions=["clipboard-write", "clipboard-read"],
    )
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(5000)

    def check_layout():
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url

    page.route("https://github.com/**", lambda route: route.abort())
    page.goto(origin)
    check_layout()
    expect(page.locator("#entry")).to_be_visible()
    if mobile:
        page.click(".enter")
    else:
        knob = page.locator(".knob").bounding_box()
        assert "round-lens" in page.locator(".knob").evaluate("el => getComputedStyle(el).backdropFilter")
        page.mouse.move(knob["x"] + 45, knob["y"] + 45)
        page.mouse.down()
        page.mouse.move(knob["x"] + 115, knob["y"] + 45, steps=5)
        page.mouse.up()
        expect(page.locator("#entry")).to_be_visible()
        page.wait_for_function("x => Math.abs(document.querySelector('.knob').getBoundingClientRect().x - x)<1", arg=knob["x"])
        page.mouse.move(knob["x"] + 45, knob["y"] + 45)
        page.mouse.down()
        page.mouse.move(knob["x"] + 234, knob["y"] + 45, steps=8)
        page.mouse.up()
    expect(page.locator("#entry")).not_to_be_visible()
    if not mobile:
        page.hover('#navigation a[href="/blog/"]')
        expect(page.locator(".directory")).to_be_visible()
        expect(page.locator('.directory a[href="/blog/cuda-notes/"]')).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator(".directory")).not_to_be_visible()
    page.click("#theme-toggle")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    if mobile:
        assert not page.evaluate("document.documentElement.classList.contains('theme-sweep')")
    else:
        page.wait_for_function("document.getAnimations().some(a => a.animationName === 'theme-wipe')")
        page.wait_for_function("!document.documentElement.classList.contains('theme-sweep')")
    page.click("#search")
    page.fill("#finder input", "CUDA")
    expect(page.locator("#finder a:visible")).to_have_count(1)
    page.keyboard.press("Escape")
    if mobile:
        page.click("#menu")
        expect(page.locator("#navigation")).to_be_visible()
        page.keyboard.press("Escape")
    page.click("#copy-source")
    assert "Home" in page.evaluate("navigator.clipboard.readText()")
    page.click(".jump")
    page.click('#sections a[href="#activity"]')
    check_layout()
    assert page.locator(".days span").count() >= 350
    prompt = page.locator(".terminal input")
    prompt.fill("help")
    prompt.press("Enter")
    expect(page.locator(".history")).to_contain_text("clear")
    prompt.fill("cd blog")
    prompt.press("Enter")
    page.wait_for_url(origin + "/blog/")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    before = page.evaluate("window.__dshBg.current()")
    page.click("#bg-toggle")
    page.wait_for_function("id => window.__dshBg.current() !== id", arg=before)
    expect(page.locator("html")).to_have_attribute("data-scene", "photo")
    page.click("#scene")
    page.click("#theme-toggle")
    check_layout()
    page.goto(origin + "/en/")
    expect(page.locator("#entry")).not_to_be_visible()
    page.goto(origin + "/?intro")
    expect(page.locator("#entry")).to_be_visible()
    page.keyboard.press("Enter")
    expect(page.locator("#entry")).not_to_be_visible()
    check_layout()
    for route in ("about/", "projects/", "en/projects/", "en/about/", "en/blog/", "404.html"):
        page.goto(origin + "/" + route)
        check_layout()
    page.goto(origin + "/")
    page.click("#search")
    page.fill("#finder input", "pku-table")
    page.press("#finder input", "Enter")
    page.wait_for_url(origin + "/projects/#pku-table")
    check_layout()

    # Supply an image before reader initialization even if the article has none.
    page.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
      const img = new Image(60, 60);
      img.src = '/favicon.svg';
      document.querySelector('.post-body').prepend(img);
    })""")
    page.goto(origin + "/blog/cuda-notes/")
    check_layout()
    if mobile:
        page.click("#toc-switch")
    section = page.locator("#toc a").nth(1)
    section.click()
    expect(section).to_have_attribute("aria-current", "location")
    assert page.evaluate("document.querySelector('progress').value") > 0
    page.locator(".copy-link").nth(1).click()
    assert page.evaluate("navigator.clipboard.readText()") == page.url
    page.click("#to-top")
    page.wait_for_function("scrollY < 5")
    page.locator(".post-body img").first.press("Enter")
    expect(page.locator("#lightbox")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#lightbox")).not_to_be_visible()
    check_layout()
    page.close()
    print(width, "OK")


if __name__ == "__main__":
    dist = Path(__file__).resolve().parents[1] / "dist"
    handler = partial(SimpleHTTPRequestHandler, directory=str(dist))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = playwright.chromium.launch()
        try:
            for width in (1340, 375):
                check_page(browser, f"http://127.0.0.1:{server.server_port}", width)
        finally:
            browser.close()
            server.shutdown()
