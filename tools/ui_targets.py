"""Follow the slide links in the contents dialog and return from every detour."""
from tools.reading import visit
from mlcourse.courseware import SLIDE_ACTIONS,SLIDE_INDEX


def verify():
    with visit() as (page,go):
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.set_default_timeout(12000)
        go("01.01")
        page.click("#contents")
        targets=page.locator("#findLesson").evaluate("""(input,ids)=>Object.fromEntries(ids.map(s=>{
            input.value=s
            input.dispatchEvent(new Event('input',{bubbles:true}))
            return [s,[...document.querySelectorAll('#found a')].map(e=>e.hash)]
        }))""",list(SLIDE_INDEX))
        for slide,(lesson,_,__,owner) in SLIDE_INDEX.items():
            dest=owner if lesson=="-" else lesson
            fragment="/s"+slide.replace("/","-") if slide in SLIDE_ACTIONS else ""
            assert targets[slide]==["#lesson/"+dest+fragment],slide
        page.click("#closeDialog")
        print("Slide search",len(targets))
        for slide,action in SLIDE_ACTIONS.items():
            dest=SLIDE_INDEX[slide][0]
            page.click("#contents")
            page.fill("#findLesson",slide)
            href="#lesson/"+dest+"/s"+slide.replace("/","-")
            page.locator(f'#found a[href="{href}"]').click()
            page.wait_for_selector("#slideTask")
            assert page.locator("#slideTask p").inner_text()==action,slide
            assert page.locator("#lessonReturn").get_attribute("href")=="#lesson/01.01"
            page.click("#lessonReturn")
            page.wait_for_selector("#slideTask",state="detached")
            page.wait_for_selector(".intro h1")
            assert page.locator(".intro h1").inner_text().startswith("01.01")
            print(slide,dest)
        for key,slug,title in [("11.10","lstm","LSTM"),("11.10","gru","GRU"),
                               ("11.11","softmax","Skip-gram"),("11.11","negative","бинарная потеря")]:
            go(key)
            page.click("#localContents summary")
            page.click(f'#localContents a[href$="/{slug}"]')
            page.wait_for_selector(f"#part-{slug}:focus")
            assert title in page.locator(f"#part-{slug}").inner_text()
            page.reload()
            page.wait_for_selector(f"#part-{slug}:focus")
            print(slug,title)
        assert not errors,errors


if __name__=="__main__":
    verify()
