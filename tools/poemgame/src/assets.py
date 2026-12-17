import base64
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
import tempfile

from .build import TEMPLATE, b64, digest
from .provider import read, save


@contextmanager
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        if Path(p.chromium.executable_path).exists():
            b = p.chromium.launch(headless=True)
        else:
            b = p.chromium.launch(channel="chrome", headless=True)
        try:
            yield b
        finally:
            b.close()


def graphic(page, spec):
    return base64.b64decode(
        page.evaluate(
            """({motif,plate})=>{
      const canvas=document.createElement('canvas');paint(canvas,motif,plate);
      return canvas.toDataURL('image/webp',.92).split(',')[1]}""",
            spec,
        )
    )


def spoken(text):
    if not shutil.which("say") or not shutil.which("ffmpeg"):
        raise ValueError("本地合成需要 macOS say 和 ffmpeg，其他设备可使用 --voice browser")
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "voice.aiff"
        subprocess.run(
            ["say", "-v", "Tingting", "-r", "167", "-o", str(f), "-f", "-"],
            input=text.encode(),
            check=True,
            capture_output=True,
            timeout=45,
        )
        return subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-i",
                str(f),
                "-ac",
                "1",
                "-b:a",
                "64k",
                "-f",
                "mp3",
                "pipe:1",
            ],
            check=True,
            capture_output=True,
            timeout=45,
        ).stdout


def cinema_images(script):
    style = (
        script["style"]
        + "。原创中国院线三维动画电影的连续叙事画帧，满幅，无黑边、无字幕、无汉字、无题名、无logo或任何标记，无排版。"
    )
    yield (
        "panorama",
        "",
        dict(
            motif="scroll",
            plate=False,
            model="gpt-image-2",
            size="1792x1440",
            prompt=style + "极具想象力的宏大远景，镜头自高处斜俯，山水有强烈的三维纵深。"
            "由主角所在的近景，沿江流一直望进天际。高规格CGI实景质感，真实精细岩体、折射水体、飞雪和体积雾，山势有中国山水的韵律。"
            "主色是饱和靛蓝、深孔雀蓝、清透的冰青。极明亮的金杏色天光照亮层云、江水与山峰边缘。明暗丰富，壮阔又宁静。"
            "天地间的景物分散错落融成真实的同一片江山，完全无界面，无装饰，无分格。"
            + script["panorama"],
        ),
    )
    for e in script["entries"]:
        yield (
            "scene",
            e["id"],
            dict(
                motif=e["motif"],
                plate=False,
                model="gpt-image-2",
                size="1536x1024",
                prompt=style
                + "像《长安三万里》影片正片一段全新的3D卡通叙事镜头，成年观众的中国古代三维动画，CG animated cartoon feature film frame. "
                "一眼看出是国漫三维卡通动画人物，角色造型适度夸张，温润饱满的卡通建模。绝对不要真人、仿真皮肤、真实头发、写实游戏CG。"
                "抓拍一个动作停在半途的生动瞬间，人物在景中，景是故事的重点。中景镜头，人物与关键景物都在中间七成的画幅内，脸在画面上半部，下方四分之一仅延续环境景物。"
                + e["scene"]
                + "。忠实还原以上景物和动作。人物不看镜头，有独特可爱的剪影而神情内敛。脸是高度概括的圆润几何形，饱满的颊骨，粗而有神的眉眼，深色卡通眼睛有一颗小小的高光，圆润微红的大鼻头。"
                "像精心雕刻的动画角色，暖赭偏红的脸干净光滑，只有一两条简化表情线。头发眉毛胡髭由流畅成束的、光滑的、完整的块面塑造，像几块弯曲的雕塑，不画真实细毛。"
                "质朴的古代中国衣饰。金橘色边缘光与温柔的青蓝色环境光，空气感和细腻的景深，丰富的明暗关系，优美开阔的场景。禁止海报、法术、侠客立绘、二维国画、文字或边框。",
            ),
        )


def jobs(script):
    if script.get("edition") == "cinema":
        yield from cinema_images(script)
    else:
        yield from classic_images(script)
    if script.get("clues") == "literary":
        return
    for e in script["entries"]:
        i = e["id"]
        yield ("hint", i, dict(text=e["hints"][1]["quote"], version=2))
        yield ("voice", i, dict(text=e["title"] + "。" + e["author"] + "。" + e["text"]))


def classic_images(script):
    common = script["style"] + "。画面不写文字、不含印章、数字或标注。画中人物保持中国古代服饰。"
    places = "，".join(
        f"{e['name']}位于画面宽的{e['point'][0]}% 高的{e['point'][1]}%" for e in script["entries"]
    )
    yield (
        "panorama",
        "",
        dict(
            motif="scroll",
            plate=False,
            prompt=common + "横构图山水长卷。" + script["panorama"] + "。从左上角量起，" + places,
        ),
    )
    for e in script["entries"]:
        i = e["id"]
        for kind in ("scene", "art"):
            framing = (
                "主体居中，底部四分之一留白。"
                if kind == "scene"
                else "完整意境画，主体在中央一半，兼顾竖版裁切。"
            )
            yield (
                kind,
                i,
                dict(motif=e["motif"], plate=kind == "art", prompt=common + framing + e[kind]),
            )


def specifications(folder, script, config):
    overrides = read(folder / "overrides.json", {})
    for kind, i, spec in jobs(script):
        key = kind + i
        if "text" in spec:
            mode = config["voice"]
            for word, replacement in script.get("pronunciation", {}).get(key, {}).items():
                spec["text"] = spec["text"].replace(word, replacement)
            if mode in ("browser", "none"):
                continue
            extension = "mp3"
        else:
            mode = config["provider"]
            extension = "webp"
            if mode == "local":
                spec["renderer"] = digest((TEMPLATE / "landscape.js").read_text())
            if overrides.get(key):
                spec["prompt"] += "。特别要求：" + overrides[key]
        yield (
            key,
            kind,
            i,
            spec,
            mode,
            folder / "assets" / kind / (key + "." + extension),
            digest([spec, mode]),
        )


def pending(folder, script, config):
    manifest = read(folder / "assets.json", {})
    for key, kind, i, spec, mode, path, signature in specifications(folder, script, config):
        old = manifest.get(key, {})
        if not path.is_file() or (old.get("signature") != signature and not old.get("locked")):
            yield key


def generate(folder, script, config, api, only=None, force=False):
    manifest = read(folder / "assets.json", {})
    changed = []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from contextlib import ExitStack

    errors = []

    def commit(job, data):
        key, kind, i, spec, mode, path, signature = job
        if not data or (path.suffix == ".webp" and data[8:12] != b"WEBP"):
            raise ValueError(f"{key} 素材格式错误")
        path.parent.mkdir(exist_ok=True, parents=True)
        if path.exists():
            back = folder / "history" / api.run / path.name
            back.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(path, back)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
        manifest[key] = dict(
            signature=signature,
            path=str(path.relative_to(folder)),
            source=mode,
            bytes=len(data),
            locked=False,
        )
        save(folder / "assets.json", manifest)
        changed.append(key)

    def remote(kind, i, spec):
        return (
            api.voice(spec["text"], kind, i)
            if "text" in spec
            else api.image(
                spec["prompt"],
                kind,
                i or "shared",
                **{k: spec[k] for k in ("model", "size") if k in spec},
            )
        )

    with ExitStack() as stack:
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=4))
        page = None
        tasks = {}
        for job in specifications(folder, script, config):
            key, kind, i, spec, mode, path, signature = job
            if only and key != only:
                continue
            old = manifest.get(key, {})
            if old.get("locked"):
                if force:
                    raise ValueError(f"{key} 已锁定")
                continue
            if not force and old.get("signature") == signature and path.is_file():
                continue
            save(folder / "prompts" / (key + ".json"), spec)
            if mode == "openai":
                tasks[pool.submit(remote, kind, i, spec)] = job
            elif mode == "system":
                commit(job, spoken(spec["text"]))
            else:
                if page is None:
                    b = stack.enter_context(browser())
                    page = b.new_page()
                    page.add_script_tag(path=str(TEMPLATE / "landscape.js"))
                commit(job, graphic(page, spec))
        for task in as_completed(tasks):
            if task.cancelled():
                continue
            try:
                commit(tasks[task], task.result())
            except Exception as exc:
                errors.append(tasks[task][0] + ": " + str(exc))
                if "HTTP 4" in str(exc):
                    for more in tasks:
                        more.cancel()
    if errors:
        raise ValueError("；".join(errors))
    return changed


def collect(folder, script, config):
    missing = list(pending(folder, script, config))
    if missing:
        raise ValueError("缺失或已变更的素材，运行 assets generate：" + ",".join(missing))
    result = {}
    for key, _, _, _, _, path, _ in specifications(folder, script, config):
        mime = "audio/mpeg" if path.suffix == ".mp3" else "image/webp"
        result[key] = "data:" + mime + ";base64," + b64(path.read_bytes())
    return result
