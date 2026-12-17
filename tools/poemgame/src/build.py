import base64
import hashlib
import json
from pathlib import Path
import re

from .grid import inspect

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "template"


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[
        :16
    ]


def b64(data):
    return base64.b64encode(data).decode("ascii")


def build(script, media, output):
    entries = script["entries"]
    cinema = script.get("edition") == "cinema"
    silent = script.get("clues") == "literary"
    payload = dict(
        fixed=script.get("fixed", []),
        edition=script.get("edition", "classic"),
        alt=script.get("alt", script["title"]),
        title=script["title"],
        panorama=script["panorama"],
        entries=entries,
        board=inspect(entries),
        media=media,
        key=digest([(e["answer"], e["id"]) for e in entries]),
    )
    chunks = {
        "CONTROLS": ""
        if silent
        else '<button id="sound" aria-label="音效" aria-pressed="true"></button>',
        "MEDIA": "'none'" if silent else "data: blob:",
        "DATA": json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace(
            "<", "\\u003c"
        ),
        "TITLE": b64((TEMPLATE / "Title.woff2").read_bytes()),
        "SONG": b64((TEMPLATE / "Song.woff2").read_bytes()),
        "LICENSE": "\n".join(f.read_text() for f in sorted(TEMPLATE.glob("OFL*.txt"))),
    }
    for key, name in [("CSS", "style.css"), ("LAND", "landscape.js"), ("GAME", "game.js")]:
        chunks[key] = "" if key == "LAND" and media else (TEMPLATE / name).read_text()
    if cinema:
        chunks["CSS"] += "\n" + (TEMPLATE / "cinema.css").read_text()
        chunks["GAME"] = (TEMPLATE / "cinema.js").read_text() + "\n" + chunks["GAME"]
    if not silent:
        chunks["GAME"] = (TEMPLATE / "audio.js").read_text() + "\n" + chunks["GAME"]
        chunks["CSS"] += "\n#sound span{display:none}" if cinema else ""
    html = re.sub(r"@@([A-Z]+)@@", lambda m: chunks[m[1]], (TEMPLATE / "index.html").read_text())
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(".tmp")
    temp.write_text(html)
    temp.replace(output)
    return {"path": str(output), "bytes": output.stat().st_size, "media": len(media)}
