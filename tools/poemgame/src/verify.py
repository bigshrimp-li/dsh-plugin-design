"""Exercise the delivered file in a new, offline browser. Never writes game state via JS."""

import hashlib

from .assets import browser
from .grid import slots
from .provider import save


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def verify(folder, script, path, mobile=False):
    out = folder / "proof" / ("mobile" if mobile else "desktop")
    out.mkdir(exist_ok=True, parents=True)
    traces = []
    errors = []
    external = []
    entries = script["entries"]
    count = len(entries)
    cinema = script.get("edition") == "cinema"
    literary = script.get("clues") == "literary"
    fixed = {(x, y): script["board"]["rows"][y][x] for x, y in script.get("fixed", [])}
    if literary:
        html = path.read_text()
        check(
            all(
                t not in html
                for t in (
                    "AudioContext",
                    "speechSynthesis",
                    "new Audio(",
                    "data:audio",
                    "朗读",
                    "听吟",
                    "音效",
                    "朗诵",
                    "听邻句",
                )
            ),
            "无声版仍包含播放代码、文案或录音",
        )
        check("media-src 'none'" in html, "需禁止播放媒体")

    def pin(e):
        return page.locator('.pin[data-id="' + e["id"] + '"]')

    def click(locator):
        if isinstance(locator, str):
            locator = page.locator(locator)
        locator.tap() if mobile else locator.click()

    def snap(name):
        page.evaluate("document.fonts.ready")
        page.screenshot(
            path=str(out / (name + ".png")),
            full_page=not page.locator("#modal").is_visible(),
            animations="disabled",
        )

    def check_layout():
        return page.evaluate("""()=>document.documentElement.scrollWidth<=window.innerWidth+1
          && [...document.querySelectorAll('button:not([hidden]), input, h2')].every(n=>{
           let r=n.getBoundingClientRect();return !r.width|| (r.x>=-1 && r.right<=innerWidth+1)
          })""")

    def wait_picture(which):
        p = page.locator(which + " img")
        p.wait_for(state="visible")
        check(
            p.evaluate("async el=>{await el.decode();return el.naturalWidth>500}"),
            "配图未加载 " + which,
        )

    def check_reading(e):
        check(
            page.locator(".source").all_text_contents() == [h["text"] for h in e["hints"]],
            "答后提示不符",
        )
        check(
            page.locator(".explain").all_text_contents() == [h["explanation"] for h in e["hints"]],
            "提示解析不符",
        )
        check(page.locator("#reflection").inner_text() == e["reflection"], "品读不符")
        check(
            page.locator("#plateArt img").evaluate("""img=>{
            const r=img.getBoundingClientRect(), p=img.parentNode.getBoundingClientRect();
            return Math.abs(p.left-r.left)<1 && Math.abs(p.top-r.top)<1 &&
              Math.abs(p.width-r.width)<1 && Math.abs(p.height-r.height)<1 &&
              getComputedStyle(img).objectFit==="cover";
        }"""),
            "答后画面偏移或变形",
        )

    def check_entrances():
        page.wait_for_function("""()=>[...document.querySelectorAll('.pin span')].every(
          el=>getComputedStyle(el).opacity==='1' && getComputedStyle(el).visibility==='visible')""")
        check(page.locator(".named .pin span:visible").count() == count, "缺少题签")
        check(
            page.evaluate("""()=>{
            const labels=[...document.querySelectorAll('.pin span, .brand, nav')];
            const boxes=labels.map(n=>n.getBoundingClientRect());
            return boxes.every((r,i)=>r.x>=0 && r.right<=innerWidth &&
              boxes.slice(i+1).every(a=>a.right<=r.left || r.right<=a.left || a.bottom<=r.top || r.bottom<=a.top))
        }"""),
            "题签重叠或越界",
        )

    def reachable(target):
        n = page.locator(target)
        n.scroll_into_view_if_needed()
        check(
            n.evaluate("""n=>{
            const r=n.getBoundingClientRect();
            return r.y>=-1 && r.bottom<=innerHeight+1 && n.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
        }"""),
            target + " 不能完整查看",
        )

    def check_grid(seen):
        for selector, values in [
            (".cell.known", seen),
            (".cell.given", {k: v for k, v in fixed.items() if k not in seen}),
        ]:
            items = page.locator(selector).evaluate_all(
                """a=>a.map(n=>[+n.style.gridColumnStart-1,+n.style.gridRowStart-1,n.textContent])"""
            )
            check(values == {(x, y): v for x, y, v in items}, selector + " 格子或字不符")
        return len(seen)

    def wait_audio():
        page.wait_for_function(
            "()=>Array.from(document.querySelectorAll('button')).some(b=>b.textContent==='停止朗读')"
        )
        page.wait_for_function("()=>window.pgAudible>0", timeout=4000)
        page.evaluate("window.pgAudible=0")

    size = dict(width=390, height=844) if mobile else dict(width=1440, height=900)
    with browser() as b:
        ctx = b.new_context(viewport=size, is_mobile=mobile, has_touch=mobile, offline=True)
        page = ctx.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "request",
            lambda req: external.append(req.url[:90]) if req.url.startswith("http") else None,
        )
        page.on("console", lambda m: errors.append(m.text[:250]) if m.type == "error" else None)
        # Observe actual playback events. Do not change application behavior.
        page.add_init_script("""window.pgAudible=0; const OriginalAudio=Audio;
          window.Audio=class extends OriginalAudio{constructor(...args){super(...args);
          this.addEventListener('timeupdate',()=>{if(this.currentTime>0&&!this.paused)window.pgAudible++})}}""")
        page.set_default_timeout(9000)
        page.set_default_navigation_timeout(60000)
        page.goto(path.resolve().as_uri(), wait_until="networkidle")
        check(page.locator(".pin").count() == count, "入口数量错误")
        check(page.locator("#solved").inner_text() == "0", "初始状态错误")
        wait_picture("#scene")
        check(check_layout(), "首页元素横向越界")
        snap("01-scroll")
        if cinema:
            click("#names")
            check_entrances()
            snap("01-names")
            click("#names")
        click("#help")
        click("#close")
        if literary:
            check_grid({})
            check(page.locator("#sound,audio").count() == 0, "音效按钮未移除")
        else:
            click("#sound")
            click("#sound")
        click("#another")
        click("#back")
        check(page.locator("#pins").is_visible(), "无法回到画卷")
        # Start with the fisherman and cross the other direction, then walk the remaining scenes.
        order = sorted(
            entries, key=lambda e: {"fisher": 0, "gate": 1, "moon": 2}.get(e["motif"], 3)
        )
        if mobile:
            order = order[::-1]
        seen = {}
        checks = 0
        for index, e in enumerate(order):
            i = e["id"]
            click(pin(e))
            wait_picture("#scene")
            check(check_layout(), i + " 谜面越界")
            check(page.locator("#number").inner_text() == i, "题号不符")
            check(page.locator("#clue1").inner_text() == e["hints"][0]["text"], "观景提示不符")
            check(page.locator("#clue2").is_hidden(), "提示提前展示")
            check(page.locator(".cell.active").count() == len(e["answer"]), i + " 高亮错误")
            if literary:
                expect = [seen.get(pos, fixed.get(pos, "")) for pos in slots(e)]
                check(
                    page.locator("#pattern b").all_text_contents() == expect,
                    i + " 已知字位置与田字格不符",
                )
                check(
                    page.locator("#clue1").get_attribute("data-label") == "诗缘", "第一提示类别错误"
                )
                check(
                    page.locator("#clue2").get_attribute("data-label") == "寻句", "第二提示类别错误"
                )
            if index == 0:
                misses = ["错", e["hints"][1]["quote"], e["title"]]
                if cinema:
                    misses.append(order[1]["answer"])
                snap("02-clue")
                for miss in misses:
                    page.locator("#answer").fill(miss)
                    click("#submit")
                    check(page.locator("#feedback.warn").is_visible(), "错误缺少反馈")
                    check(page.locator("#solved").inner_text() == "0", "误判完成")
                page.locator("#answer").fill("")
            click("#more")
            check(
                page.locator("#clue2").is_visible()
                and page.locator("#clue2").inner_text() == e["hints"][1]["text"],
                "邻句提示不符",
            )
            if literary and index == 0:
                click("#more")
                check(page.locator("#clue2").is_hidden(), "无法收起第二条提示")
                click("#more")
            has_audio = not literary and (folder / "assets/hint" / ("hint" + i + ".mp3")).is_file()
            if has_audio:
                wait_audio()
                checks += 1
            if index == 0:
                snap("03-hints")
            if literary and e["id"] == "02":
                snap("03-farewell")
            if cinema and mobile and e["motif"] == "fisher":
                snap("03-fisher")
            page.locator("#answer").fill(" " + e["answer"] + "。")
            if index % 2:
                page.locator("#answer").press("Enter")
            else:
                click("#submit")
            wait_picture("#plateArt")
            check(page.locator(".page h2").inner_text() == e["title"], "题名不符")
            check(
                page.locator(".by").inner_text() == e["dynasty"] + " · " + e["author"], "作者不符"
            )
            check(page.locator(".lines").text_content() == e["text"], "全诗不符")
            check(
                page.locator(".lines mark").inner_text().strip("，。！？、；") == e["answer"],
                "高亮不符",
            )
            check(check_layout(), i + " 诗画卡越界")
            if literary:
                check(page.locator("#recite,audio").count() == 0, "答后残留播放按钮")
                check(
                    page.locator(".meaning h3").all_text_contents() == ["诗缘", "寻句"],
                    "提示解析类别不符",
                )
            if cinema:
                check_reading(e)
                check(
                    page.evaluate("""()=>{
                    const a=document.querySelector('#scene img'), b=document.querySelector('#plateArt img');
                    return a.src===b.src && getComputedStyle(a).objectPosition===getComputedStyle(b).objectPosition
                      && Math.abs(a.clientWidth-b.clientWidth)<1 && Math.abs(a.clientHeight-b.clientHeight)<1
                }"""),
                    i + " 答前答后不是同一内画或取景变化",
                )
                if mobile and e["motif"] == "fisher":
                    snap("04-fisher")
            if index == 0 or e["motif"] == "pear":
                snap("04-plate" if index == 0 else "05-long")
            if has_audio:
                click("#recite")
                wait_audio()
                checks += 1
            if cinema:
                if has_audio and page.locator("#recite").inner_text() == "停止朗读":
                    click("#recite")
                reachable(".lines>div:last-child")
                reachable("#reflection")
                reachable("#continue")
                if mobile and (index == 0 or e["motif"] in ("pear", "fisher")):
                    snap("notes-" + i)
            click("#continue")
            check(page.locator("#solved").inner_text() == str(index + 1), i + " 总数错误")
            seen.update(dict(zip(slots(e), e["answer"])))
            traces.append(dict(id=i, known=check_grid(seen), accepted=True, title=e["title"]))
            if index == 2:
                page.reload(wait_until="networkidle")
                check(page.locator("#solved").inner_text() == "3", "刷新后进度丢失")
            if index == count // 2:
                snap("06-progress")
        check(page.locator(".pop h2").inner_text() == "满卷皆诗", "结算未出现")
        check(
            f"猜中 {count} 句" in page.locator(".pop p").inner_text()
            and "赏读 0 句" in page.locator(".pop p").inner_text(),
            "结算数错误",
        )
        check(page.locator(".cell.known").count() == page.locator(".cell").count(), "有空格未填写")
        if cinema:
            check(page.locator(".lib .collected img").count() == count, "诗集配图缺失")
        snap("07-win")
        click("#close")
        snap("08-complete")
        click("#recap")
        click(".lib button:first-child")
        wait_picture("#plateArt")
        if cinema:
            check_reading(entries[0])
        click("#close")
        click("#restart")
        click("#cancel")
        check(page.locator("#solved").inner_text() == str(count), "取消重置失败")
        click("#restart")
        click("#yes")
        check(page.locator("#solved").inner_text() == "0", "重置失败")
        check_grid({})
        # A player can solve a scene with only the first clue.
        click(pin(order[0]))
        check(page.locator("#clue2").is_hidden(), "重置后第二提示仍可见")
        page.locator("#answer").fill(order[0]["answer"])
        click("#submit")
        check(page.locator(".stamp").inner_text() == "妙手得之", "首条提示解题标记错误")
        if cinema:
            check_reading(order[0])
            click("#nextScene")
            check(page.locator("#number").inner_text() != order[0]["id"], "下一景未切换")
            check(page.locator("#clue2").is_hidden(), "下一景提示提前显示")
            click("#back")
        else:
            click("#continue")
        click("#restart")
        click("#yes")
        crossing = page.locator('.cell[aria-label*="/"]').first
        click(crossing)
        n = page.locator("#number").inner_text()
        click(crossing)
        check(page.locator("#number").inner_text() != n, "交叉方向切换失败")
        click("#reveal")
        click("#yes")
        check(page.locator(".stamp").inner_text() == "赏读原诗", "赏读标记错误")
        click("#continue")
        click("#library")
        check(
            "猜中 0 句" in page.locator(".pop p").inner_text()
            and "赏读 1 句" in page.locator(".pop p").inner_text(),
            "赏读被当作猜中",
        )
        click("#close")
        check(not errors and not external, str(errors + external))
        version = b.version
        ctx.close()
    report = dict(
        html_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        viewport=size,
        browser=version,
        touch=mobile,
        answers=traces,
        total=count,
        hints=count * 2,
        known=len(seen),
        audio_playbacks=checks,
        completed=True,
        revealed_in_win=0,
        reload=True,
        reset=True,
        first_hint_only=True,
        network_requests=external,
        errors=errors,
    )
    if cinema:
        report.update(
            explanations=count * 2,
            reflections=count,
            same_frame=count,
            labels_checked=True,
            reviewed=True,
        )
    if literary:
        report.update(silent=True, initial_letters=len(fixed), starters_preserved=True)
    save(out / "report.json", report)
    return report
