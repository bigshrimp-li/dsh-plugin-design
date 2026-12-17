"""Offline generator checks. No model requests, personal settings, or browser required."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from catalog.winter import candidates
from src import assets, cli, grid, plan, provider
from src.build import build

ROOT = Path(__file__).resolve().parents[1]
CINEMA = ROOT / "tests/fixtures/cinema"


def local_config(n=12):
    return cli.config(cli.parser().parse_args(["init", "--count", str(n)]))


def manuscript(n=12):
    cfg = local_config(n)
    script = plan.layout(cfg, candidates())
    plan.plan(None, cfg, script)
    return script


class LayoutTests(unittest.TestCase):
    def test_all_sizes_connected_and_complete(self):
        for n in range(12, 16):
            with self.subTest(n=n):
                s = manuscript(n)
                self.assertEqual([], plan.validate(s, n))
                b = s["board"]
                used = sum(len(row.replace("·", "")) for row in b["rows"])
                self.assertEqual(used + b["crossings"], sum(len(e["answer"]) for e in s["entries"]))
                self.assertGreaterEqual(b["crossings"], n - 1)
                for e in s["entries"]:
                    self.assertEqual(
                        "".join(b["rows"][y][x] for x, y in grid.slots(e)), e["answer"]
                    )

    def test_reject_outside_range(self):
        for n in (0, 11, 16):
            with self.assertRaises(ValueError):
                local_config(n)

    def test_reject_conflict_parallel_and_disconnect(self):
        first = dict(answer="白日依山尽", x=0, y=0, dir="H")
        for bad in [
            dict(first, dir="V", answer="黄河入海流"),
            dict(first),
            dict(first, y=3),
            dict(first, y=1),
        ]:
            with self.assertRaises(ValueError):
                grid.inspect([first, bad])

    def test_fallback_uses_distinct_works(self):
        cfg = {**local_config(), "provider": "openai", "count": 2}
        pool = candidates()[:2]
        pool[0]["answer"] = "黄河入海流"
        result = plan.layout(cfg, pool)
        self.assertEqual(len({e["title"] for e in result["entries"]}), 2)
        self.assertEqual(result["board"]["crossings"], 1)


class ScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = manuscript()

    def test_hint_count_leaks_quotes_and_subtitles(self):
        for case in ("third", "leak", "other", "quote", "subtitle"):
            with self.subTest(case=case):
                s = deepcopy(self.script)
                hints = s["entries"][0]["hints"]
                if case == "third":
                    hints.append(hints[0])
                elif case == "leak":
                    hints[0]["text"] = "白日，依山尽。"
                elif case == "other":
                    hints[0]["text"] = s["entries"][1]["answer"]
                elif case == "quote":
                    hints[1].update(quote="更上一层楼", text="更上一层楼")
                else:
                    hints[1]["text"] = "接出上一句"
                self.assertTrue(plan.validate(s, 12))

    def test_wrong_grid_and_overlapping_pins(self):
        s = deepcopy(self.script)
        s["board"]["rows"][0] = ""
        s["entries"][0]["point"] = s["entries"][1]["point"]
        self.assertEqual(len(plan.validate(s, 12)), 2)

    def test_draft_escapes_model_data_and_does_not_embed_key(self):
        s = deepcopy(self.script)
        s["entries"][0]["name"] = "</script><script>danger()</script>"
        with (
            TemporaryDirectory() as d,
            patch.dict("os.environ", OPENAI_API_KEY="test-key-sentinel"),
        ):
            dest = Path(d) / "draft.html"
            build(s, {}, dest)
            html = dest.read_text()
            self.assertNotIn("test-key-sentinel", html)
            self.assertNotIn("</script><script>danger()", html)
            self.assertIn("connect-src 'none'", html)
            self.assertNotIn("@@DATA@@", html)

    def test_change_one_hint_keeps_artwork(self):
        s = deepcopy(self.script)
        with TemporaryDirectory() as folder:
            d = Path(folder)

            def specs():
                return {r[0]: r[-1] for r in assets.specifications(d, s, local_config())}

            before = specs()
            plan.hints(None, local_config(), s, "01", 1, "落日将隐，诗人看见了什么？")
            self.assertEqual(before, specs())
            s["entries"][0]["scene"] += "夕阳靠近山顶。"
            self.assertEqual([k for k, v in specs().items() if before[k] != v], ["scene01"])

    def test_unchanged_project_skips_work(self):
        with TemporaryDirectory() as folder:
            d = Path(folder)
            s = self.script
            cfg = local_config()
            provider.save(d / "project.json", cfg)
            provider.save(d / "script.json", s)
            manifest = {}
            for key, _, _, _, _, path, sig in assets.specifications(d, s, cfg):
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(b"RIFF0000WEBP")
                manifest[key] = {"signature": sig}
            provider.save(d / "assets.json", manifest)
            api = provider.API(d)
            args = cli.parser().parse_args(["resume", folder])
            with patch.object(api, "call", side_effect=AssertionError("Unexpected API call")):
                cli.run(args, "build", d, api)
                self.assertEqual(cli.run(args, "resume", d, api)["status"], "up_to_date")
                path.unlink()
                self.assertEqual(cli.status(d, cfg)["pending"], [key])


class CinemaTests(unittest.TestCase):
    def setUp(self):
        self.script = provider.read(CINEMA / "script.json")
        self.cfg = provider.read(CINEMA / "project.json")

    def test_script_and_blind_guesses(self):
        self.assertEqual(plan.validate(self.script, 12), [])
        written = provider.read(CINEMA / "blind.json")["items"]
        clues = plan.blind_clues(self.script["entries"])
        for e, clue, guess in zip(self.script["entries"], clues, written, strict=True):
            self.assertEqual(e["id"], guess["id"])
            self.assertEqual(e["answer"], guess["guess"])
            self.assertFalse(guess["ambiguous"])
            self.assertEqual(set(clue), {"id", "length", "hints"})
            self.assertNotIn("explanation", json.dumps(clue))
            self.assertNotIn(e["answer"], json.dumps(clue, ensure_ascii=False))

    def test_invalid_readings(self):
        for field in ["reflection", "focus", "scene", "voice", "quote"]:
            with self.subTest(field=field):
                s = deepcopy(self.script)
                e = s["entries"][0]
                if field in ("reflection", "focus"):
                    e.pop(field)
                elif field == "quote":
                    e["hints"][1]["explanation"] = "不引用相邻句"
                else:
                    e["hints"][int(field == "voice")].pop("explanation")
                self.assertTrue(plan.validate(s, 12))

    def test_one_picture_per_poem_and_no_rerender_for_readings(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)

            def specs():
                return {r[0]: r[-1] for r in assets.specifications(d, self.script, self.cfg)}

            jobs = specs()
            self.assertEqual(len(jobs), 13)
            self.assertIn("panorama", jobs)
            self.assertEqual(sum(k.startswith("scene") for k in jobs), 12)
            self.assertFalse(any(k.startswith("art") for k in jobs))
            self.script["entries"][1]["hints"][0]["explanation"] += "一句品读。"
            self.assertEqual(jobs, specs())
            self.script["entries"][1]["scene"] += "一盏灯。"
            self.assertEqual([k for k, v in specs().items() if jobs[k] != v], ["scene02"])

    def test_generate_readings_and_regenerate_second_hint(self):
        e = deepcopy(self.script["entries"][0])
        before = deepcopy(e)
        new = {k: v for k, v in e.items() if k != "art"}
        for key in ("art", "scene", "reflection", "hints", "focus"):
            e.pop(key)
        s = dict(edition="cinema", clues="literary", entries=[e])
        correct = dict(items=[dict(id=e["id"], guess=e["answer"], ambiguous=False)])
        with patch.object(plan, "ask", side_effect=[dict(items=[new]), correct]) as stub:
            plan.hints(None, self.cfg, s)
            self.assertNotIn("explanation", json.dumps(stub.call_args.args[3]))
        self.assertEqual(e, before)
        second = deepcopy(new)
        second["hints"][1]["explanation"] += "再读一遍。"
        second["scene"] = "不应更改"
        with patch.object(plan, "ask", side_effect=[dict(items=[second]), correct]):
            plan.hints(None, self.cfg, s, e["id"], 2)
        self.assertEqual(e["hints"][1], second["hints"][1])
        self.assertEqual(e["scene"], before["scene"])
        self.assertEqual(e["hints"][0], before["hints"][0])

    def test_snow_theme_is_mandatory(self):
        for e in self.script["entries"]:
            plan.check_theme(e, "雪")
        with self.assertRaises(ValueError):
            plan.check_theme(
                dict(text="白日依山尽，黄河入海流。欲穷千里目，更上一层楼。", answer="白日依山尽"),
                "雪",
            )
        s = deepcopy(self.script)
        s["entries"][9].pop("theme_link")
        self.assertTrue(plan.validate(s, 12))

    def test_one_initial_character_for_each_sentence(self):
        entries = self.script["entries"]
        self.assertEqual(self.script["fixed"], grid.starters(entries))
        given = set(map(tuple, self.script["fixed"]))
        self.assertEqual(len(given), 7)
        self.assertTrue(all(len(given.intersection(grid.slots(e))) == 1 for e in entries))
        for points in [[], [[99, 99]], self.script["fixed"] * 2, self.script["fixed"][:-1]]:
            with self.assertRaises(ValueError):
                grid.check_starters(entries, points)

    def test_no_audio_or_speech_in_output(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "game.html"
            build(self.script, {}, path)
            html = path.read_text()
            for word in [
                "AudioContext",
                "speechSynthesis",
                "朗读",
                "听吟",
                "音效",
                "听邻句",
                "data:audio/",
            ]:
                self.assertNotIn(word, html)
            self.assertIn("media-src 'none'", html)
            self.assertIn("诗缘", html)
            self.assertEqual(len(list(assets.jobs(self.script))), 13)

    def test_legacy_cinema_can_be_rebuilt(self):
        old = deepcopy(self.script)
        old.pop("clues")
        old.pop("fixed")
        for e in old["entries"]:
            e["hints"][0]["kind"] = "scene"
            e["hints"][1]["kind"] = "voice"
        self.assertEqual(len(list(assets.jobs(old))), 37)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "game.html"
            build(old, {}, path)
            self.assertIn("speechSynthesis", path.read_text())

    def test_default_literary_settings(self):
        cfg = cli.config(
            cli.parser().parse_args(["init", "--edition", "cinema", "--provider", "openai"])
        )
        self.assertEqual(
            (cfg["voice"], cfg["clues"], cfg["theme_char"]), ("none", "literary", "雪")
        )
        for e in self.script["entries"]:
            item = plan.anchored_entry(e)
            self.assertIn(item["required_quote"], plan.adjacent(e))
            self.assertNotEqual(item["required_quote"], e["answer"])

    def test_edition_selection_and_pricing(self):
        def edition(*args):
            return cli.config(cli.parser().parse_args(["init", *args]))["edition"]

        self.assertEqual(edition(), "classic")
        self.assertEqual(edition("--provider", "openai", "--edition", "cinema"), "cinema")
        self.assertEqual(edition("--provider", "openai", "--edition", "classic"), "classic")
        self.assertEqual(
            provider.cost("gpt-image-2", dict(input_tokens=555, output_tokens=5488)), 0.167415
        )


class AgentTests(unittest.TestCase):
    def test_argument_failure_stays_json(self):
        p = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "create", "--count", "bad", "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)["error"]["code"], "ArgumentError")

    def test_receipts_include_unknown_and_cached_tokens(self):
        self.assertIsNone(provider.cost(provider.TEXT, None))
        self.assertAlmostEqual(
            provider.cost(
                provider.TEXT,
                dict(
                    input_tokens=1000,
                    input_tokens_details=dict(cached_tokens=100),
                    output_tokens=100,
                ),
            ),
            0.0011325,
        )
        self.assertAlmostEqual(
            provider.cost(
                provider.AUDIO,
                dict(
                    prompt_tokens=100,
                    completion_tokens=200,
                    completion_tokens_details=dict(audio_tokens=150),
                ),
            ),
            0.01035,
        )
        self.assertAlmostEqual(
            provider.cost(provider.IMAGE, dict(input_tokens=200, output_tokens=1372)), 0.04216
        )
        rows = [
            dict(run="one", item="shared", stage="panorama", usd=0.05),
            dict(run="two", item="04", stage="voice", usd=None),
        ]
        with TemporaryDirectory() as folder:
            d = Path(folder)
            (d / "usage.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            result = provider.costs(d, "two")
            self.assertEqual(result["last_run"]["unpriced"], 1)
            self.assertEqual(result["total"], dict(requests=2, estimated_usd=0.05, unpriced=1))


if __name__ == "__main__":
    unittest.main()
