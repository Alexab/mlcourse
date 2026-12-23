"""Check both offline and online navigation without any requests to publishers."""

from urllib.parse import urlsplit

from playwright.sync_api import expect

from mlcourse.sources import REFERENCES
from tools.student import goto, visit


def check(engine):
    with visit(engine) as (page, origin, _, errors):
        page.set_default_timeout(16000)
        requests = []

        def intercept(route):
            if urlsplit(route.request.url).hostname == "127.0.0.1":
                return route.continue_()
            requests.append(route.request.url)
            route.fulfill(status=200, body="source", content_type="text/html")

        page.context.route("**/*", intercept)
        goto(page, origin, "08.06")
        page.wait_for_selector("#formula .katex")
        page.evaluate("document.fonts.ready")
        ref = REFERENCES["08.06"]
        primary = page.locator(".sources a[data-reference]")
        expect(primary).to_have_attribute("href", ref["url"])
        assert not requests
        for action in ("exact", "general", "choose", "timeout", "timeoutGeneral", "offline"):

            def simulate(route):
                assert route.request.post_data_json == {"key": "08.06"}
                if action == "offline":
                    return route.abort()
                route.fulfill(json={"action": action})

            if action.startswith("timeout"):
                page.evaluate("""()=>{
                  const original=window.fetch
                  window.fetch=(url,options)=>{
                    if(url!='/api/resolve_link')return original(url,options)
                    window.fetch=original
                    return new Promise(resolve=>setTimeout(()=>resolve(new Response('{"action":"general"}')),1300))
                  }
                }""")
            page.route("**/api/resolve_link", simulate)
            primary.scroll_into_view_if_needed()
            y = page.evaluate("scrollY")
            with page.expect_popup() as popup:
                if action.startswith("timeout"):
                    primary.evaluate("a=>{a.click();a.click()}")
                else:
                    primary.click()
            tab = popup.value
            if action in ("exact", "general"):
                tab.wait_for_url(ref["url" if action == "exact" else "general"])
                if action == "general":
                    expect(page.locator(".sourceOptions:visible").first).to_contain_text("недоступен")
            else:
                expect(tab.locator("[role=status]")).to_contain_text("Выберите ссылку", timeout=2500)
                if action.startswith("timeout"):
                    page.wait_for_timeout(450)
                assert tab.url == "about:blank"
                assert tab.locator("a").count() == 2
                assert len(page.context.pages) == 2
                index = int(action in ("offline", "timeoutGeneral"))
                tab.locator("a").nth(index).click()
                tab.wait_for_url(ref["general" if index else "url"])
            assert abs(page.evaluate("scrollY") - y) < 6
            assert page.url.endswith("#lesson/08.06")
            tab.close()
            page.unroute("**/api/resolve_link", simulate)
            print(engine, action, "OK")
        page.evaluate("window.open=()=>null")
        primary.click()
        expect(page.locator(".sources .sourceOptions")).to_contain_text("заблокирована")
        assert len(requests) == 6, requests
        assert not errors, errors


if __name__ == "__main__":
    for engine in ("chromium", "firefox"):
        check(engine)
