"""The CLI is a thin dispatcher. Nothing in built HTML calls the provider."""

import argparse
import json
from pathlib import Path
import re
import shutil
import sys

from . import assets, plan
from .build import TEMPLATE, build, digest
from .provider import API, costs, read, save

GROUPS = {
    "poems": ["generate"],
    "grid": ["generate"],
    "hints": ["generate", "regenerate"],
    "scene": ["plan"],
    "assets": ["generate", "regenerate"],
}
COMMANDS = [
    "init",
    "create",
    "resume",
    "status",
    "validate",
    "lock",
    "unlock",
    "preview",
    "build",
    "test",
    "cost",
]
STAGES = [
    "poems.generate",
    "grid.generate",
    "hints.generate",
    "scene.plan",
    "assets.generate",
    "build",
]


class GameParser(argparse.ArgumentParser):
    def error(self, message):
        if "--json" not in sys.argv[1:]:
            super().error(message)
        print(
            json.dumps(
                dict(
                    schema_version=1,
                    command=sys.argv[1],
                    ok=False,
                    error=dict(code="ArgumentError", message=message),
                ),
                ensure_ascii=False,
            )
        )
        self.exit(2)


def parser():
    a = GameParser(prog="poemgame", description="脚本驱动的离线古诗游戏生成器")
    a.add_argument("action", choices=COMMANDS + list(GROUPS))
    a.add_argument("arguments", nargs="*", help="[generate|regenerate|plan] 项目目录")
    a.add_argument("--output")
    a.add_argument("--theme")
    a.add_argument("--brief")
    a.add_argument("--count", type=int)
    a.add_argument("--seed", type=int)
    a.add_argument("--style")
    a.add_argument(
        "--edition",
        choices=["classic", "cinema"],
        default="classic",
        help="classic 绘本或 cinema 电影版",
    )
    a.add_argument("--difficulty", default="mixed")
    a.add_argument("--provider", choices=["local", "openai"], default="local")
    a.add_argument("--voice", choices=["browser", "system", "openai", "none"])
    a.add_argument("--theme-char", help="每首诗都须以这一个字扣题")
    a.add_argument("--id")
    a.add_argument("--type", choices=["panorama", "scene", "art", "artwork", "hint", "voice"])
    a.add_argument("--hint", type=int, choices=[1, 2])
    a.add_argument("--instruction", default="")
    for flag in ("last-run", "total", "by-question", "draft", "json", "mobile"):
        a.add_argument("--" + flag, action="store_true")
    return a


def config(args):
    local = args.provider == "local"
    edition = args.edition
    if local and edition == "cinema":
        raise ValueError("内置绘本为 classic 版，新建电影版请用 --provider openai --edition cinema")
    if local and (
        args.theme not in (None, "踏雪寻诗", "冬雪")
        or args.brief
        or args.style
        or args.difficulty != "mixed"
    ):
        raise ValueError("本地绘本内置踏雪寻诗。自由主题、描述、风格和难度请用 --provider openai。")
    literary = edition == "cinema" and args.voice in (None, "none")
    if args.voice == "none" and not literary:
        raise ValueError("无声文学版请用 --edition cinema")
    if args.theme_char and (
        not literary or len(args.theme_char) != 1 or not plan.WORD.fullmatch(args.theme_char)
    ):
        raise ValueError("文学版请指定一个汉字作为主题字")
    if args.voice == "openai" and local:
        raise ValueError("本地模式不使用 API")
    n = 12 if args.count is None else args.count
    if n not in range(12, 16):
        raise ValueError("本版支持 12 至 15 句")
    if args.theme and not re.fullmatch(r"[\w·， -]{1,24}", args.theme):
        raise ValueError("主题应为 1 至 24 个汉字、字母或数字")
    return dict(
        theme=args.theme or ("踏雪寻诗" if not args.brief else "画中寻诗"),
        count=n,
        brief=args.brief or "",
        seed=2 if args.seed is None else args.seed,
        provider=args.provider,
        edition=edition,
        difficulty=args.difficulty,
        voice="none" if literary else args.voice or ("browser" if local else "openai"),
        clues="literary" if literary else "classic",
        theme_char=(
            args.theme_char
            or ("雪" if "雪" in (args.theme or ("踏雪寻诗" if not args.brief else "")) else None)
        )
        if literary
        else None,
        style=args.style
        or (
            plan.CINEMA
            if edition == "cinema"
            else plan.STYLE
            if local
            else "青绿山水，宋画留白，色调和物候符合主题"
        ),
    )


def path_for(folder, s, draft=False):
    return (
        folder
        / "dist"
        / ("preview.html" if draft else re.sub(r"[^\w·， -]", "_", s["title"]) + ".html")
    )


def asset_key(args, script):
    kind = "art" if args.type == "artwork" else args.type
    if script.get("edition") == "cinema" and kind == "art":
        kind = "scene"
    if kind == "panorama":
        return kind
    if not kind or not args.id or not any(a["id"] == args.id for a in script["entries"]):
        raise ValueError("请指定 --type 及正确的 --id，例如 --type scene --id 08")
    return kind + args.id


def signature(script, folder):
    return digest(
        [
            script,
            read(folder / "assets.json"),
            {f.name: digest(f.read_bytes().hex()) for f in TEMPLATE.iterdir() if f.is_file()},
        ]
    )


def status(folder, cfg):
    script = read(folder / "script.json")
    state = read(folder / "state.json", {})
    next_action = state.get("next", "poems.generate")
    issues = []
    missing = []
    if script and next_action in ("assets.generate", "build", "done"):
        issues = plan.validate(script, cfg["count"])
        if issues:
            next_action = "validate"
        else:
            missing = list(assets.pending(folder, script, cfg))
            if missing:
                next_action = "assets.generate"
            elif not path_for(folder, script).exists() or state.get("built") != signature(
                script, folder
            ):
                next_action = "build"
            else:
                next_action = "done"
    return dict(
        project=folder.name,
        provider=cfg["provider"],
        next_action=next_action,
        errors=issues,
        pending=missing,
    )


def run(args, cmd, d, api):
    cfgpath = d / "project.json"
    scriptpath = d / "script.json"
    cfg = read(cfgpath)
    if cmd in ("create", "init"):
        if cfg or (d.exists() and any(d.iterdir())):
            raise ValueError("输出目录已有内容，请使用新目录或 resume")
        cfg = config(args)
        save(cfgpath, cfg)
        (d / "brief.md").write_text(cfg["brief"] or cfg["theme"])
        if cmd == "init":
            return cfg
    if not cfg:
        raise ValueError("找不到 project.json，请先 init 或 create")
    s = read(scriptpath)
    if cmd == "cost":
        result = costs(d)
        for name in ("last_run", "total", "by_question"):
            if getattr(args, name):
                return result[name]
        return result
    if cmd == "status":
        return status(d, cfg)
    if cmd == "test":
        if status(d, cfg)["next_action"] != "done":
            raise ValueError("请先构建最新游戏")

        from .verify import verify

        return verify(d, s, path_for(d, s), args.mobile)
    if cmd == "validate":
        if not s:
            raise ValueError("需先生成脚本")
        plan.require_valid(s, cfg["count"])
        warnings = list(s.get("review", [])) + [
            e["id"] + " 提示未通过盲猜" for e in s["entries"] if not e.get("blind_ok", True)
        ]
        return dict(valid=True, board=s["board"], warnings=warnings)
    if cmd in ("lock", "unlock"):
        if not s:
            raise ValueError("请先生成脚本和素材")
        key = asset_key(args, s)
        manifest = read(d / "assets.json", {})
        if key not in manifest:
            raise ValueError("找不到该素材 " + key)
        manifest[key]["locked"] = cmd == "lock"
        save(d / "assets.json", manifest)
        return manifest[key]
    if cmd in ("resume", "create"):
        stage = status(d, cfg)["next_action"]
        if stage == "done":
            return dict(status="up_to_date", path=str(path_for(d, s)))
        if stage == "validate":
            plan.require_valid(s, cfg["count"])
        tasks = STAGES[STAGES.index(stage) :]
    else:
        tasks = [cmd]
    out = {}
    for stage in tasks:
        if stage == "poems.generate":
            if cmd == "poems.generate" and args.count is not None and args.count < cfg["count"]:
                raise ValueError("候选数不能少于目标题数")
            pool = plan.poems(api, cfg)
            if args.count and cmd == "poems.generate":
                pool = pool[: args.count]
            save(d / "candidates.json", pool)
            out["candidates"] = len(pool)
        elif stage == "grid.generate":
            if cmd == "grid.generate" and args.count is not None:
                if not 12 <= args.count <= 15:
                    raise ValueError("请指定 12 至 15 句")
                cfg["count"] = args.count
            if cmd == "grid.generate" and args.seed is not None:
                cfg["seed"] = args.seed
            s = plan.layout(cfg, read(d / "candidates.json", []))
            save(cfgpath, cfg)
            out["board"] = s["board"]
        elif not s:
            raise ValueError("找不到脚本，先执行 grid generate")
        elif stage.startswith("hints."):
            target = None
            if stage == "hints.regenerate":
                if not args.id:
                    raise ValueError("需要 --id")
                target = args.id
            plan.hints(api, cfg, s, target, args.hint, args.instruction)
            if not target:
                for e in s["entries"]:
                    if e.get("blind_ok") is False:
                        plan.hints(
                            api,
                            cfg,
                            s,
                            e["id"],
                            2,
                            "注明作者和题名，明确指出是原诗第几句及相邻句的关系。",
                        )

            for e in s["entries"]:
                plan.check_hints(e, s.get("clues") == "literary")
            out["blind_review"] = {e["id"]: e.get("blind_ok") for e in s["entries"]}
        elif stage == "scene.plan":
            plan.plan(api, cfg, s)
        elif stage.startswith("assets."):
            plan.require_valid(s, cfg["count"])
            if s.get("review") or any(e.get("blind_ok") is False for e in s["entries"]):
                raise ValueError(
                    "先运行 validate 并修订脚本里的 review / blind_ok，避免错误提示进入成品"
                )
            force = stage == "assets.regenerate"
            key = asset_key(args, s) if force else None
            if force and not any(k == key for k, *rest in assets.specifications(d, s, cfg)):
                raise ValueError("当前模式下无此素材")
            if force and args.instruction:
                if read(d / "assets.json", {}).get(key, {}).get("locked"):
                    raise ValueError(key + " 已锁定")
                if cfg["provider"] != "openai" or args.type in ("hint", "voice"):
                    raise ValueError("美术修改说明仅适用于 OpenAI 图片模式")
                save(
                    d / "overrides.json", {**read(d / "overrides.json", {}), key: args.instruction}
                )
            out["changed"] = assets.generate(d, s, cfg, api, key, force)
        elif stage in ("build", "preview"):
            plan.require_valid(s, cfg["count"])
            draft = stage == "preview"
            media = {} if draft else assets.collect(d, s, cfg)
            out.update(build(s, media, path_for(d, s, draft)))
            if not draft:
                save(d / "state.json", dict(next="done", built=signature(s, d)))
        if stage in ("grid.generate", "scene.plan", "hints.generate", "hints.regenerate"):
            if scriptpath.exists():
                back = d / "history" / api.run / (stage + ".json")
                back.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(scriptpath, back)
            save(scriptpath, s)
        if stage not in ("build", "preview"):
            nxt = STAGES[STAGES.index(stage) + 1] if stage in STAGES else "assets.generate"
            save(d / "state.json", {"next": nxt})
    return out


def main():
    a = parser()
    args = a.parse_args()
    cmd = args.action
    if cmd in GROUPS:
        if not args.arguments or args.arguments[0] not in GROUPS[cmd]:
            a.error("操作可选 " + ",".join(GROUPS[cmd]))
        cmd += "." + args.arguments.pop(0)
    if len(args.arguments) + int(bool(args.output)) > 1:
        a.error("项目目录只能指定一次")
    d = Path(args.output or (args.arguments or ["snow"])[0]).expanduser().resolve()
    api = API(d)
    reply = dict(schema_version=1, command=cmd, ok=False)
    try:
        reply.update(ok=True, data=run(args, cmd, d, api))
        if cmd not in ("cost", "validate", "test", "status", "preview", "lock", "unlock"):
            report = costs(d, api.run)
            if report["last_run"]["requests"] or not (d / "cost.json").exists():
                save(d / "cost.json", report)
            reply["cost"] = report["last_run"]
            reply["total"] = report["total"]
    except Exception as exc:
        reply["ok"] = False
        reply["error"] = {
            "code": type(exc).__name__,
            "message": str(exc)[:550] or "数据格式不符，请检查阶段输出",
        }
        if (d / "usage.jsonl").is_file():
            reply["cost"] = costs(d, api.run)["last_run"]
    print(json.dumps(reply, ensure_ascii=False, indent=None if args.json else 2))
    sys.exit(0 if reply["ok"] else 1)
