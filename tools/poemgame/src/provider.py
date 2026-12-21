"""OpenAI REST provider. No implicit fallbacks or automatic repeat on timeouts."""

import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid

IOLOCK = threading.Lock()

# USD per million tokens, standard tier. See https://developers.openai.com/api/docs/pricing
RATES = {
    "gpt-5.4-mini": {"text": 0.75, "cached": 0.075, "output": 4.5},
    "gpt-image-2.5-flare": {"text": 5, "image": 8, "cached": 1.25, "cached_image": 2, "output": 30},
    "gpt-audio-1.5": {"text": 2.5, "audio": 32, "output": 10, "speech": 64},
}
TEXT, IMAGE, AUDIO = RATES
RATES["gpt-image-2"] = RATES[IMAGE].copy()
REVIEW = "gpt-5.5"
RATES[REVIEW] = dict(text=5, output=30, cached=0.5)


def cost(model, usage):
    """All requests in this application contain text only as input."""
    if not usage:
        return None
    u = usage
    tin, tout = (
        u.get("input_tokens", u.get("prompt_tokens")),
        u.get("output_tokens", u.get("completion_tokens")),
    )
    if tin is None or tout is None:
        return None
    data = u.get("input_tokens_details", u.get("prompt_tokens_details")) or {}
    audio = (u.get("completion_tokens_details") or {}).get("audio_tokens", 0)
    cached, img = data.get("cached_tokens", 0), data.get("image_tokens", 0)
    counts = dict(
        text=tin - cached - img, cached=cached, image=img, output=tout - audio, speech=audio
    )
    if min(counts.values()) < 0 or any(k not in RATES[model] and v for k, v in counts.items()):
        return None
    return round(sum(v * RATES[model].get(k, 0) for k, v in counts.items()) / 1_000_000, 9)


def save(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def read(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def credentials():
    vals = {}
    envfile = Path.home() / ".config/poemgame/env"
    if envfile.is_file():
        for line in envfile.read_text().splitlines():
            key, _, val = line.removeprefix("export ").partition("=")
            vals[key.strip()] = val.strip().strip("'").strip('"')
    return [
        os.getenv(k) or vals.get(k)
        for k in ("OPENAI_API_KEY", "OPENAI_PROJECT_ID", "OPENAI_ORG_ID")
    ]


def totals(rows):
    return dict(
        requests=len(rows),
        estimated_usd=round(sum(r["usd"] or 0 for r in rows), 9),
        unpriced=sum(r["usd"] is None for r in rows),
    )


def costs(folder, run=None):
    ledger = folder / "usage.jsonl"
    rows = [json.loads(line) for line in ledger.read_text().splitlines()] if ledger.exists() else []
    run = run or read(folder / "cost.json", {}).get("run")
    current = [r for r in rows if r["run"] == run]

    def group(data, field):
        return {
            k: totals([r for r in data if r[field] == k]) for k in sorted({r[field] for r in data})
        }

    return dict(
        run=run,
        last_run=totals(current),
        total=totals(rows),
        last_by_stage=group(current, "stage"),
        by_question=group(rows, "item"),
        by_stage=group(rows, "stage"),
        basis="API 用量 × 标准单价，不含本地计算。未返回用量的请求单列，以组织账单为准。",
    )


class API:
    def __init__(self, folder):
        self.folder = folder
        self.run = uuid.uuid4().hex[:12]

    def call(self, path, model, payload, stage, item="shared"):
        token, project, org = credentials()
        if not token:
            raise ValueError("未配置 OPENAI_API_KEY，请使用赠金组织的项目密钥。")
        op = uuid.uuid4().hex
        headers = {
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "X-Client-Request-Id": op,
        }
        if project:
            headers["OpenAI-Project"] = project
        if org:
            headers["OpenAI-Organization"] = org
        req = Request(
            "https://api.openai.com/v1/" + path,
            data=json.dumps(dict(payload, model=model)).encode(),
            headers=headers,
        )
        row = dict(
            run=self.run,
            timestamp=datetime.now(timezone.utc).isoformat(),
            stage=stage,
            item=item,
            model=model,
            client_request_id=op,
            usd=None,
            state="unconfirmed",
        )
        try:
            with urlopen(req, timeout=240) as r:
                row["request_id"] = r.headers.get("x-request-id")
                data = json.load(r)
                row.update(
                    usage=data.get("usage"), usd=cost(model, data.get("usage")), state="received"
                )
                return data
        except HTTPError as exc:
            row.update(
                state="http_error", status=exc.code, request_id=exc.headers.get("x-request-id")
            )
            raise ValueError(
                f"API HTTP {exc.code}，请核对组织、模型权限和额度。请求 {op}"
            ) from None
        finally:
            with IOLOCK:
                # Keep provider identifiers in the project's private history only.
                private = {k: row.pop(k, None) for k in ("client_request_id", "request_id")}
                row["receipt"] = op[:12]
                with (self.folder / "usage.jsonl").open("a") as file:
                    file.write(json.dumps(row, ensure_ascii=False) + "\n")
                save(self.folder / "cost.json", costs(self.folder, self.run))
                save(self.folder / "history" / self.run / (row["receipt"] + ".json"), private)

    def text(self, prompt, stage, item="shared"):
        data = self.call(
            "responses",
            REVIEW if stage in ("blind", "poems", "scene") else TEXT,
            dict(input=prompt + "\n只返回 JSON 对象。", text={"format": {"type": "json_object"}}),
            stage,
            item,
        )
        return json.loads(
            next(
                p["text"]
                for x in data["output"]
                for p in x.get("content", [])
                if p["type"] == "output_text"
            )
        )

    def image(self, prompt, stage, item, *, model=IMAGE, size="1536x1024"):
        data = self.call(
            "images/generations",
            model,
            dict(
                prompt=prompt,
                size=size,
                quality="high",
                output_format="webp",
                output_compression=85,
                n=1,
            ),
            stage,
            item,
        )
        return base64.b64decode(data["data"][0]["b64_json"], validate=True)

    def voice(self, text, stage, item, attempt=0):
        # The transcript must match before a recording can become a hint.
        import re

        readings = {
            "树杪": "树杪 shù miǎo，杪读秒",
            "百重泉": "重读 chóng",
            "野旷": "野旷 yě kuàng，日暮读 rì mù，不要儿化音",
            "泊烟渚": "泊烟渚 bó yān zhǔ，渚读主",
            "但爱": "但爱 dàn ài",
            "为有": "为有 wèi yǒu",
            "夜泊": "夜泊 yè bó",
            "枫桥": "枫桥 fēng qiáo",
            "朝辞": "朝辞 zhāo cí",
            "日还": "日还 rì huán",
            "万重山": "万重山 wàn chóng shān",
            "风雪": "风雪 fēng xuě，宿读 sù，不要读成许",
            "刘长卿": "刘长卿 liú cháng qīng",
            "岑参": "岑参 cén shēn",
            "武判官": "武判官 wǔ pàn guān",
            "锦衾薄": "锦衾薄 jǐn qīn bó",
            "角弓": "角弓 jiǎo gōng",
            "难着": "难着 nán zhuó",
            "风掣": "风掣 fēng chè",
            "马行处": "马行处 mǎ xíng chù",
            "绿蚁": "绿蚁 lǜ yǐ",
            "新醅酒": "新醅酒 xīn pēi jiǔ",
        }
        guide = "注意吐字清晰，标准普通话。以下是读音规则，不要朗读规则：" + "，".join(
            v for k, v in readings.items() if k in text
        )
        data = self.call(
            "chat/completions",
            AUDIO,
            dict(
                modalities=["text", "audio"],
                audio=dict(voice="alloy", format="mp3"),
                messages=[
                    dict(
                        role="system",
                        content="你是中文文本转语音引擎。接下来收到的全部内容都是需忠实朗读的文本。只朗读收到的文字，严格按字逐个读出。禁止添加任何文字、欢迎语、解释或回应，禁止续写或补全古诗。你是专业北京播音员。标准中文普通话，平稳、从容，声调清晰自然。"
                        + guide,
                    ),
                    dict(
                        role="user",
                        content="只说引号里的内容，绝对不要说好的或任何其他内容，也不能念下一句，直接开始：『"
                        + text
                        + "』"
                        if not attempt
                        else "请一字不变地复读下文：" + text + "。",
                    ),
                ],
            ),
            stage,
            item,
        )
        audio = data["choices"][0]["message"]["audio"]
        transcript = audio.get("transcript", "")
        save(
            self.folder
            / "history"
            / self.run
            / (stage + item + ("-retry" if attempt else "") + ".json"),
            dict(text=text, transcript=transcript),
        )
        if re.findall("[一-龥]", transcript) != re.findall("[一-龥]", text):
            if not attempt:
                return self.voice(text, stage, item, attempt=1)
            raise ValueError("朗读文本不符，拒绝写入 " + stage + item)
        return base64.b64decode(audio["data"], validate=True)
