import tempfile
import threading
from contextlib import contextmanager

from playwright.sync_api import sync_playwright

from mlcourse.server import create_server


@contextmanager
def visit(browser="chromium", home=None):
    with tempfile.TemporaryDirectory() as h, sync_playwright() as pw:
        server = create_server(str(home or h))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        bb = getattr(pw, browser).launch()
        p = bb.new_page(viewport=dict(width=1366, height=768))
        p.set_default_timeout(12000)
        origin = f"http://127.0.0.1:{server.server_port}/"
        errs = []

        def intercept(route):
            if route.request.url.startswith(origin):
                route.continue_()
            else:
                errs.append("external " + route.request.url[:100])
                route.abort()

        p.context.route("**/*", intercept)
        p.on("pageerror", lambda e: errs.append((p.url, e.stack or str(e))))
        p.on("response", lambda r: errs.append([r.url.split("/")[-1], r.status]) if r.status >= 400 else None)
        try:
            p.goto(origin + "#home")
            p.wait_for_selector("#learnerName,.hero")
            if p.is_visible("#learnerName"):
                p.fill("#learnerName", "Тестовый профиль")
                p.click("#profileForm button")
            p.wait_for_selector(".hero")
            yield p, origin, server.service.store, errs
        finally:
            bb.close()
            server.shutdown()
            server.server_close()
            server.service.jobs.close()


def opened(p, k):
    p.wait_for_function(
        'k=>document.querySelector(".intro h1")?.textContent.startsWith(k)', arg=k, timeout=50000
    )


def goto(p, o, k):
    p.goto(o + "#lesson/" + k)
    opened(p, k.split("/")[0])


def click(p, sel):
    p.locator(sel).first.click(timeout=5500)
