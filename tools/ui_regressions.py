"""Short offline acceptance and race checks for the reviewed changes."""

from playwright.sync_api import expect

from tools.student import goto, opened, visit
from tools.ui_content import test_inline_nested_content
from tools.ui_itineraries import search
from tools.ui_student_route import verify_next


def hold(p, op):
    p.evaluate(
        """op=>{
        const request=window.fetch
        window.release=null
        window.fetch=async (url,options)=>{
            if(url!='/api/'+op)return request(url,options)
            window.fetch=request
            const response=await request(url,options)
            window.held=await response.json()
            await new Promise(resolve=>window.release=resolve)
            return new Response(JSON.stringify(window.held))
        }
    }""",
        op,
    )


def release(p):
    p.evaluate("()=>{window.release();window.release=null}")
    p.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))")


def stale_result(p, db):
    def adjust(selector, value):
        previous = p.get_attribute("#graphic", "data-render-seq")
        p.locator(selector).first.evaluate(
            """(el,value)=>{
            el.value=value
            el.dispatchEvent(new Event('input',{bubbles:true}))
        }""",
            value,
        )
        p.wait_for_function(
            "prior=>document.querySelector('#graphic').dataset.renderSeq!==prior", arg=previous
        )

    p.locator("#moreKnobs summary").click()
    for name, val in [("slope", 0.75), ("b", 0.5), ("noise", 4)]:
        adjust(f"[data-key={name}]", val)
    adjust("#step", 4)
    assert p.input_value("#step") == "4"
    hold(p, "transfer")
    p.click("#tryBonus")
    p.wait_for_function("()=>!!window.release")
    assert p.evaluate("window.held.correct")
    adjust("[data-key=noise]", 3.8)
    release(p)
    expect(p.locator("#bonusDone")).to_be_hidden()
    assert not p.inner_text("#bonusResult")
    p.click("#tryBonus")
    expect(p.locator("#bonusResult")).to_contain_text("Получено")
    adjust("[data-key=noise]", 4)
    p.click("#tryBonus")
    expect(p.locator("#bonusDone")).to_be_visible()
    assert db.progress()["01.04"] == 0


def bandwidth(p):
    p.wait_for_selector("#formula .katex")
    control = p.locator("[data-key=adapt]").first
    p.locator("#moreKnobs").evaluate_all("ds=>ds.forEach(d=>d.open=true)")
    k = p.locator("[data-key=k]").first
    expect(k).to_be_hidden()
    control.select_option("1")
    expect(k).to_be_visible()
    expect(p.locator("#explain")).to_contain_text("номером 6")
    expect(p.locator(".player")).to_be_hidden()
    control.select_option("0")
    expect(k).to_be_hidden()
    expect(p.locator(".player")).to_be_visible()


def check():
    with visit() as (p, o, db, errors):
        test_inline_nested_content(p)
        goto(p, o, "01.09")
        p.click("[data-tab=tasks]")
        assert "RBF" not in p.inner_text("#exercises")
        goto(p, o, "02.08")
        bandwidth(p)
        goto(p, o, "P.02/5")
        p.locator('.labLinks a[href="#lesson/02.02"]').press("Enter")
        opened(p, "02.02")
        assert p.get_attribute("#lessonReturn", "href") == "#lesson/P.02/5"
        p.locator("#lessonReturn").press("Enter")
        opened(p, "P.02")
        p.click("#lessonNext")
        opened(p, "P.03")
        search(p, "P.04")
        expect(p.locator("#lessonReturn")).to_have_text("↩ Вернуться в маршрут")
        p.click("#lessonReturn")
        opened(p, "P.03")
        assert p.get_attribute("#lessonNext", "href") == "#lesson/P.06/5"
        # Isolate a wrong transition in this temporary DOM.
        p.locator("#lessonNext").evaluate("a=>a.setAttribute('href','#lesson/P.05/5')")
        try:
            verify_next(p, "P.03", "#lesson/P.06/5")
        except AssertionError as exc:
            assert exc.args[0] == ("P.03", "next", "#lesson/P.05/5", "#lesson/P.06/5")
        else:
            raise AssertionError("P.03: missed a broken next link")
        goto(p, o, "P.12")
        p.click("[data-tab=tasks]")
        p.click("#labSubmit")
        assert "Сначала" in p.inner_text("#labOutcome")
        goto(p, o, "01.04")
        p.wait_for_selector("#formula .katex")
        stale_result(p, db)
        # Revisit a saved scene. Hold its initial request while leaving the page.
        goto(p, o, "01.09")
        hold(p, "scene")
        p.goto(o + "#lesson/01.04")
        p.wait_for_function("()=>!!window.release")
        goto(p, o, "02.02")
        release(p)
        assert not errors, errors
        assert p.url.endswith("#lesson/02.02")
        print("Nested content, recommendations, lab routes, stale scene and bonus OK")


if __name__ == "__main__":
    check()
