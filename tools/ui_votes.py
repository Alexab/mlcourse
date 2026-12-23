from tools.student import goto, visit


def check():
    for browser in ["chromium", "firefox"]:
        with visit(browser) as (p, o, db, errs):
            goto(p, o, "02.02")
            p.wait_for_selector("#formula .katex")
            outp = []
            for k in (1, 2, 3):
                for t in range(k + 1):

                    def alter(sel, n):
                        seq = p.locator("#graphic").get_attribute("data-render-seq")
                        p.locator(sel).first.evaluate(
                            "(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}", str(n)
                        )
                        p.wait_for_function(
                            "old=>document.querySelector('#graphic').getAttribute('data-render-seq')!==old",
                            arg=seq,
                        )

                    if t == 0:
                        if int(p.input_value("#step")) > 0:
                            alter("#step", 0)
                        alter("[data-key=k]", k)
                    else:
                        alter("#step", t)
                    m = p.inner_text("#metrics").splitlines()

                    def val(n):
                        return m[m.index(n) + 1]

                    result = [
                        p.locator("#graphic .layer-links path").count(),
                        int(val("Открыто A")),
                        int(val("Открыто B")),
                        val("Итог по всем k"),
                    ]
                    expected = [t, min(1, t), max(0, t - 1), ["A", "ничья", "B"][k - 1]]
                    outp.append([k, t, result, expected, result == expected])
                    print(browser, k, t, result, expected, flush=True)
                    assert result == expected and not errs, (browser, k, t, result, errs)
            print(db.progress(), flush=True)


if __name__ == "__main__":
    check()
