import json
import re

from catalog.winter import candidates

from .grid import check_starters, inspect, solve, starters
from .provider import save

WINTER = "山中暮雪，一川烟水"
STYLE = "青绿山水，宋画，冬日暖阳"
CINEMA = "盛唐奇想与人间烟火，外画是有大胆空间尺度的奇幻山水，内画是原创三维国漫电影叙事镜头，服饰与作品时代相符。"
WORD = re.compile("[\u3400-\u9fff]+")
MANUSCRIPT = "script.json"


def adjacent(e):
    parts = WORD.findall(e["text"])
    n = parts.index(e["answer"])
    return [parts[j] for j in (n - 1, n + 1) if 0 <= j < len(parts)]


def check_poem(e):
    for k in ("answer", "author", "title", "dynasty", "text", "name", "motif"):
        if not isinstance(e.get(k), str) or not e[k].strip():
            raise ValueError("缺失诗词字段 " + k)
    if (
        not WORD.fullmatch(e["answer"])
        or len(e["answer"]) not in (5, 7)
        or e["answer"] not in WORD.findall(e["text"])
        or not adjacent(e)
    ):
        raise ValueError("需完整抄录五言或七言诗句 " + e["answer"])
    if len(WORD.findall(e["text"])) < 4 or e.get("difficulty") not in (1, 2, 3):
        raise ValueError("原诗或难度缺失 " + e["answer"])


def check_hints(e, literary=False):
    hints = e.get("hints", [])
    expected = ["context", "verse"] if literary else ["scene", "voice"]
    if len(hints) != 2 or [h.get("kind") for h in hints] != expected:
        raise ValueError("需要诗缘和寻句两条文字提示" if literary else "需要观景和吟诵两条提示")
    if any(not h.get("text") or e["answer"] in "".join(WORD.findall(h["text"])) for h in hints):
        raise ValueError("提示为空或直接写出了答案")
    if hints[1].get("quote") not in adjacent(e):
        raise ValueError("提示引用应为相邻诗句")
    if hints[1]["quote"] not in hints[1]["text"]:
        raise ValueError("第二条提示应包含相邻原句")
    if not e.get("scene") or not e.get("art"):
        raise ValueError("缺失配图描述")


def check_readings(e):
    for h in e["hints"]:
        if not isinstance(h.get("explanation"), str) or not h["explanation"].strip():
            raise ValueError("两条提示都需要答后解析")
    voice = e["hints"][1]
    if voice["quote"] not in "".join(WORD.findall(voice["explanation"])):
        raise ValueError("第二条解析应引用相邻原句")
    if not isinstance(e.get("reflection"), str) or not e["reflection"].strip():
        raise ValueError("缺少诗意品读")
    if not isinstance(e.get("focus"), (float, int)) or not 0 <= e["focus"] <= 100:
        raise ValueError("内画焦点应为 0 至 100 的百分数")


def blind_clues(entries):
    return [
        dict(
            id=e["id"],
            length=len(e["answer"]),
            hints=[{k: h[k] for k in ("kind", "text", "quote") if k in h} for h in e["hints"]],
        )
        for e in entries
    ]


def validate(script, count):
    errors = []
    literary = script.get("clues") == "literary"
    entries = script["entries"]
    if len(entries) != count:
        errors.append("题数与项目设置不符")
    if not script.get("panorama") or not script.get("title"):
        errors.append("缺少画卷描述或标题")
    try:
        if literary:
            check_starters(entries, script.get("fixed"))
        if script["board"] != inspect(entries):
            errors.append("田字格与答案不一致")
    except (KeyError, ValueError, TypeError) as exc:
        errors.append("布局错误 " + str(exc))
    points = []
    used = set()
    answers = {entry.get("answer") for entry in entries if isinstance(entry.get("answer"), str)}
    for n, e in enumerate(entries, 1):
        try:
            check_poem(e)
            check_hints(e, literary)
            check_theme(e, script.get("theme_char"))
            if script.get("edition") == "cinema":
                check_readings(e)
            if any(
                answer and answer in "".join(WORD.findall(hint["text"]))
                for hint in e["hints"]
                for answer in answers
            ):
                raise ValueError("提示中出现了其他题的答案")
            if e["id"] != f"{n:02}":
                raise ValueError("题号应依次为 01、02…")
            if sum(e["answer"] in WORD.findall(a["text"]) for a in entries) > 1:
                raise ValueError("原文会泄露其他题的答案")
            if any(
                a["title"] == e["title"] and a["author"] == e["author"] for a in entries if a != e
            ):
                raise ValueError("重复作品")
            for line in [e["answer"], *e.get("aliases", [])]:
                if line in used or not WORD.fullmatch(line):
                    raise ValueError("无效答案或重复异文")
                used.add(line)
            x, y = e["point"]
            if not (6 <= x <= 94 and 7 <= y <= 86) or any(
                (x - u) ** 2 + (y - v) ** 2 < 12**2 for u, v in points
            ):
                raise ValueError("入口超出画面或相距太近")
            points.append((x, y))
        except (KeyError, ValueError, TypeError, IndexError) as exc:
            errors.append(f"{n:02} {exc}")
    return errors


def ask(api, stage, prompt, data, item="shared"):
    s = prompt + "\n" + json.dumps(data, ensure_ascii=False)
    save(api.folder / "prompts" / f"{stage}-{item}.json", {"input": s})
    response = api.text(s, stage, item)
    save(api.folder / "history" / api.run / f"{stage}-{item}.json", response)
    return response


def check_theme(e, char):
    if not char:
        return
    if char not in e["text"]:
        raise ValueError("原诗偏离主题，缺少「" + char + "」")
    if char not in e["answer"] and not (
        any(char in part for part in adjacent(e)) and e.get("theme_link", "").strip()
    ):
        raise ValueError("目标句须直接扣题，或与相邻句共同写出主题并说明关联")


def poems(api, cfg):
    if cfg["provider"] == "local":
        return candidates()
    count = cfg["count"]
    theme = cfg.get("theme_char")
    note = (
        f"每个目标句都要直接写「{theme}」。仅允许用相邻句含「{theme}」的紧密比喻作为例外，此时另写 theme_link 说明目标句和主题的关系。只写其他季节或一般山水的句子不合题。"
        if theme
        else ""
    )
    res = ask(
        api,
        "poems",
        f"""选出 {count * 3} 首主题契合、画面各异的中国古诗，包含一些经典名句。
目标句为连续的五字或七字，彼此多有相同常用字，便于交叉填字。避开冷僻异文。
只用古代作品。不得编造原诗。完整抄录题目、作者、朝代、标点和原文。
返回 {{"items":[{{"answer":"五字或七字","title":"诗名","dynasty":"朝代","author":"作者",
"text":"完整诗文","difficulty":1,"name":"二字景名","motif":"独特的英文场景名"}}]}}。难度 1至3。"""
        + note,
        cfg,
    )
    pool = []
    for e in res["items"]:
        try:
            check_poem(e)
            check_theme(e, theme)
        except (ValueError, KeyError, TypeError):
            continue
        if not any(
            a["answer"] == e["answer"]
            or (a["title"], a["author"]) == (e["title"], e["author"])
            or e["answer"] in WORD.findall(a["text"])
            or a["answer"] in WORD.findall(e["text"])
            for a in pool
        ):
            pool.append(e)
    if len(pool) < count:
        raise ValueError("有效候选不足，检查 history 中的响应")
    return pool


def layout(cfg, pool):
    n = cfg["count"]
    if cfg["provider"] == "local":
        pool = pool[:n]
    try:
        entries = solve(pool, n, cfg["seed"], width=300 if 13 <= len(pool) <= 15 else 110)
    except ValueError:
        if cfg["provider"] == "local":
            raise
        # Preserve the selected works and choose different lines before paying for another pool.
        candidates = list(pool)
        for poem in pool:
            for line in WORD.findall(poem["text"]):
                if len(line) in (5, 7) and not any(
                    line in WORD.findall(a["text"]) for a in pool if a != poem
                ):
                    if cfg.get("theme_char") and cfg["theme_char"] not in line:
                        continue
                    if line != poem["answer"]:
                        candidates.append(dict(poem, answer=line))
        entries = solve(candidates, n, cfg["seed"], width=90)
    edition = cfg.get("edition", "classic")
    options = {}
    if cfg.get("clues") == "literary":
        options.update(clues="literary", fixed=starters(entries), theme_char=cfg.get("theme_char"))
    return dict(
        **options,
        edition=edition,
        version=3 if options else 2 if edition == "cinema" else 1,
        title=cfg["theme"],
        style=cfg["style"],
        entries=entries,
        board=inspect(entries),
    )


def anchored_entry(e):
    parts = WORD.findall(e["text"])
    index = parts.index(e["answer"])
    # Stay within the couplet unless a line is unpaired.
    neighbor = index - 1 if index % 2 or index + 1 == len(parts) else index + 1
    return dict(
        e,
        target_number=index + 1,
        required_quote=parts[neighbor],
        direction="补引句的下一句" if neighbor < index else "补引句的上一句",
    )


def hints(api, cfg, script, target=None, hint_num=None, request=""):
    chosen = [e for e in script["entries"] if not target or e["id"] == target]
    if not chosen:
        raise ValueError("没有这个题号")
    if cfg["provider"] == "local":
        if target:
            e = chosen[0]
            if request:
                if hint_num not in (1, 2):
                    raise ValueError(
                        "本地替换提示请指定 --hint 1 或 2，--instruction 直接作为新文案"
                    )
                e["hints"][hint_num - 1]["text"] = request
            else:
                e["hints"] = next(a for a in candidates() if a["answer"] == e["answer"])["hints"]
        return
    cinema = script.get("edition") == "cinema"
    prompt = """为每道题设计两条递进提示，第一条具体描述画中情境和提问，第二条必须给出准确的题名、诗人、所求位置和相邻原句，
清楚指出所猜的前后关系。提示不得直接含答案。每条不超过44字。scene 是对应第一条的局部场景画面描述，
art 是完成后的全诗意境画，二者应有明显区别。JSON 结构
{"items":[{"id":"01","name":"与目标句相符的独特二字景名","hints":[{"kind":"scene","text":"..."},{"kind":"voice","text":"...","quote":"不含标点的相邻句"}],
"scene":"...","art":"..."}]}"""
    if cinema:
        prompt = """为每道题设计且只设计两条递进提示，面向熟悉程度不同的成年古诗爱好者。
第一条是画面里可见的细节与问题，留有联想余地。第二条给出准确的相邻原句并明确要猜上一句或下一句，可结合题名和作者。
两条 text 均不得泄露任何答案，每条不超过40字。scene 是一幅有真实动作、人物神情、具体景物的国漫电影画面说明。
答对后在同一幅画中阅读原诗与解析。每条提示各自有一段仅在答后展示的 explanation，30到55字。
观景解析从实际景物或人物动作推回答案用字。听吟解析必须完整引用 quote，说明相邻句与目标句的位置和文意关系。
reflection 是另选一处细节的全诗品读，20至40字。分清画面联想和原诗，避免附会。
focus 为画面主体横向位置百分比。只修改指定提示时，其余内容原样保留。按此结构返回
{"items":[{"id":"01","name":"二字景名","alt":"不泄露答案的简短画面描述","focus":50,
"hints":[{"kind":"scene","text":"...","explanation":"..."},{"kind":"voice","text":"...","quote":"不含标点的相邻句","explanation":"..."}],
"scene":"...","reflection":"..."}]}"""
    literary = script.get("clues") == "literary"
    if literary:
        prompt = """你是给成年诗词爱好者出谜的文学编辑。按原诗为每题写两条递进的文字线索，每条约30至48字。
「诗缘」从作者经历、别号、生平、诗中人物关系、写作缘由、组诗呼应等可靠事实入手，留一个悬念，暂不直报篇名或原句。
「寻句」在文学背景上再给明确抓手，点出诗人及所求句的位置，严格按照 direction 指向第 target_number 句，只引用指定的 required_quote，用转折、对仗、设问等引人回忆。两条均不可写出答案。
两段提示独立于图像，禁止描摹画面、让人看图找物、提示声音、要求播放或编造轶事。语气像诗笺小引，清简有余味。难字别号尽量留在第一条，第二条要让初学者也能接句。
每条 explanation 是答对后才显示的解析，逐一解释那条提示，第二段用指定的邻句 required_quote 解释答案，准确写明前后关系。quote 必须与 required_quote 完全相同，text 和 explanation 均须完整包含该邻句，不得擅自更换。reflection 再品出一句诗的妙处，避免重复或空泛评判。各段20至55字。
scene 描述一幅原创三维国漫镜头，人物的处境、物候与朝代须符合原诗。给定 scene 时保留既有分镜和景名。只改一条时，保留其余内容。
返回 {"items":[{"id":"01","name":"二字景名","scene":"分镜","alt":"不泄题的简短描述","focus":50,
"hints":[{"kind":"context","text":"诗缘","explanation":"解意"},{"kind":"verse","text":"寻句","quote":"不含标点的相邻句","explanation":"解句"}],"reflection":"品读"}]}"""
    response = ask(
        api,
        "hints",
        prompt,
        dict(
            entries=[anchored_entry(e) for e in chosen] if literary else chosen,
            change=request,
            number=hint_num,
        ),
        target or "shared",
    )
    for e in chosen:
        new = next(a for a in response["items"] if a["id"] == e["id"])
        if literary and hint_num != 1:
            expected = anchored_entry(e)["required_quote"]
            v = new["hints"][1]
            if v.get("quote", "").strip("「」“”，。！？ ") != expected or expected not in v["text"]:
                raise ValueError(e["id"] + " 的寻句提示未按原诗引用「" + expected + "」")
            v["quote"] = expected
            if expected not in v["explanation"]:
                v["explanation"] = "从「" + expected + "」读起。" + v["explanation"]
        if new.get("name") and not target:
            e["name"] = new["name"][:4]
        if hint_num:
            e["hints"][hint_num - 1] = new["hints"][hint_num - 1]
            if hint_num == 1 and not literary:
                e["scene"] = new["scene"]
        else:
            e.update(hints=new["hints"], scene=new["scene"])
            if not cinema:
                e["art"] = new["art"]
        if cinema:
            if not hint_num or (hint_num == 1 and not literary):
                e.update(art=e["scene"], focus=new.get("focus", 50), alt=new.get("alt", e["name"]))
            if not hint_num:
                e["reflection"] = new["reflection"]
            check_readings(e)
        check_hints(e, literary)
    # Blind second pass only sees the clues, not the manuscript/answer key.
    guesses = ask(
        api,
        "blind",
        """你是猜诗玩家。按题名、上下句顺序推理唯一原句，不能直接抄提示里给出的邻句。仅在有多种同样合理答案时标记歧义。
返回 {"items":[{"id":"01","guess":"无标点原句","ambiguous":false}]}""",
        blind_clues(chosen),
        target or "shared",
    )
    for e in chosen:
        g = next(a for a in guesses["items"] if a["id"] == e["id"])
        e["blind_ok"] = g["guess"] == e["answer"] and g["ambiguous"] is False


def plan(api, cfg, script):
    if cfg["provider"] == "local":
        script["panorama"] = WINTER
        return
    guidance = ""
    if script.get("edition") == "cinema":
        guidance = "按主题设计凌空天河般大胆的奇幻空间，详细写出各处地标和相对位置，保留画面上下缘的界面空间。各题要检查解析是否符合画面和诗句。"
    response = ask(
        api,
        "scene",
        """将各题入口安排在同一幅山水画中，保证地标可辨识。按题号返回位置。
以左上为原点，x 为宽度百分比 7..93，y 为高度百分比 8..85。任意两个点直线距离不小于 14。
审读作者、朝代、全诗、答案及提示，若发现错误，列出需要校对的题号和原因。正确的不要列出；若全部正确则 issues 必须是空数组。
以 JSON 输出 {"panorama":"统一构图、物体位置及色调","points":{"01":[12,24]},"issues":[]}"""
        + guidance,
        script,
    )
    script["panorama"] = response["panorama"]
    script["review"] = [x for x in response["issues"] if "均正确，无需校对" not in str(x)]
    # Snap conflicting entrances to the nearest free point, keeping the bottom strip clear.
    used = []
    for e in script["entries"]:
        x, y = response["points"][e["id"]]
        free = (
            (i, j)
            for i in range(7, 94)
            for j in range(8, 86)
            if all((i - u) ** 2 + (j - v) ** 2 >= 14**2 for u, v in used)
        )
        e["point"] = list(min(free, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2))
        used.append(e["point"])


def require_valid(script, count):
    issues = validate(script, count)
    if issues:
        raise ValueError("；".join(issues))
    return script
