"""Regression tests for Workstream 2 backend speed, accuracy, parsing, and telemetry fixes."""

import asyncio
import base64
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from PIL import Image

import journal as journal_module
import main
from vision_images import collect_image_evidence, displayed_single_choices


def _png_data_url() -> str:
    buf = BytesIO()
    Image.new("RGB", (12, 12), "white").save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


class Workstream2RegressionTests(unittest.IsolatedAsyncioTestCase):
    async def test_solve_generation_passes_reasoning_effort_without_json_object_wrapper(self):
        create = Mock(return_value=SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content='[{"type":"mcq","answer":"Option A: 42"}]'))],
            usage=SimpleNamespace(prompt_tokens=20, completion_tokens=15),
        ))
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        with patch.object(main, "_groq_clients", [client]), patch.object(main, "_groq_key_cooldowns", {}), \
             patch.object(main, "_groq_disabled_until", 0.0), patch.object(main, "TEXT_MODELS", ["openai/gpt-oss-120b"]):
            res = await main.solve_questions(main.PageContent(text="What is 6*7?\nA. 42\nB. 43", practice_type="mcq"))
        self.assertIn("Option A: 42", res["results"])
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["reasoning_effort"], main.GROQ_REASONING_EFFORT)
        self.assertNotIn("response_format", kwargs)

    async def test_try_groq_uses_retry_after_header_for_rate_limit_cooldown(self):
        class RateLimited(Exception):
            status_code = 429
            response = SimpleNamespace(headers={"retry-after": "42"})

        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=Mock(side_effect=RateLimited("429")))))
        cooldowns = {}
        with patch.object(main, "_groq_clients", [client]), patch.object(main, "_groq_key_cooldowns", cooldowns), \
             patch.object(main, "_groq_disabled_until", 0.0):
            with self.assertRaises(HTTPException) as caught:
                await main.try_groq([{"role": "user", "content": "hi"}], model="openai/gpt-oss-120b")
        self.assertEqual(caught.exception.status_code, 429)
        self.assertGreaterEqual(int(caught.exception.headers["Retry-After"]), 40)

    async def test_vision_verification_enables_json_object_and_reasoning_effort_for_any_model(self):
        solve = SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content='[{"type":"mcq","answer":"Option A: 4"}]'))])
        verify = SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content='{"readable":true,"answers":[{"id":1,"answer":"Option A: 4"}]}'))])
        create = Mock(side_effect=[solve, verify])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        with patch.object(main, "_groq_clients", [client]), patch.object(main, "VISION_MODELS", ["qwen/qwen3.8-27b"]), \
             patch.object(main, "_vision_key_cooldowns", {}), patch.object(main, "compress_image_base64", return_value="img"):
            result = await main.solve_vision(main.VisionContent(
                image="img", text="What?\nA. 4\nB. 5", practice_type="mcq", verify_answer=True,
            ))
        self.assertTrue(result["answer_verified"])
        self.assertEqual(create.call_args_list[0].kwargs["reasoning_effort"], main.GROQ_REASONING_EFFORT)
        self.assertNotIn("response_format", create.call_args_list[0].kwargs)
        self.assertEqual(create.call_args_list[1].kwargs["response_format"], {"type": "json_object"})
        self.assertEqual(create.call_args_list[1].kwargs["reasoning_effort"], main.GROQ_REASONING_EFFORT)

    async def test_collect_image_evidence_runs_batches_concurrently_in_order(self):
        active = 0
        max_active = 0

        async def fake_complete(messages, model):
            nonlocal active, max_active
            active += 1
            max_active = max(max_active, active)
            await asyncio.sleep(0.02)
            active -= 1
            prompt = messages[1]["content"][0]["text"]
            ids = json.loads(prompt.split("in order: ", 1)[1].split(". ", 1)[0])
            return json.dumps({"images": [{"id": idx, "text": f"image-{idx}"} for idx in ids]})

        blocks = [{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{i}"}} for i in range(5)]
        out = json.loads(await collect_image_evidence(blocks, [1, 2, 3, 4, 5], "Q", "m", fake_complete))
        self.assertEqual(max_active, 2)
        self.assertEqual([item["id"] for item in out["images"]], [1, 2, 3, 4, 5])

    async def test_vision_code_scan_without_verify_or_text_uses_vision_reviewer_with_screenshot(self):
        code_reply = json.dumps([{
            "type": "code", "title": "Solution", "language": "python",
            "approach": "Print result.", "time_complexity": "O(1)", "space_complexity": "O(1)",
            "code": "print(1)",
        }])
        review_reply = json.dumps({"verdict": "pass", "issues": []})
        create = Mock(side_effect=[
            SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=code_reply))]),
            SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=review_reply))]),
        ])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        with patch.object(main, "_groq_clients", [client]), patch.object(main, "VISION_MODELS", ["qwen/qwen3.8-27b"]), \
             patch.object(main, "_vision_key_cooldowns", {}), \
             patch.object(main, "try_independent_code_review", AsyncMock()) as text_reviewer:
            res = await main.solve_vision(main.VisionContent(
                image=_png_data_url(), practice_type="code", language="python", verify_answer=False, text="",
            ))
        self.assertEqual(res["language"], "python")
        text_reviewer.assert_not_awaited()
        self.assertEqual(create.call_count, 2)
        review_content = create.call_args_list[1].kwargs["messages"][1]["content"]
        self.assertTrue(any(isinstance(b, dict) and b.get("type") == "image_url" for b in review_content))

    async def test_solve_never_silently_self_confirms_when_alternate_verifier_fails(self):
        primary = json.dumps([{"type": "mcq", "answer": "Option A: Yes"}])

        async def groq_side_effect(messages, model=None, **kwargs):
            if model == "openai/gpt-oss-120b":
                return primary
            raise RuntimeError("verifier down")

        groq_mock = AsyncMock(side_effect=groq_side_effect)
        with patch.object(main, "try_groq", groq_mock), \
             patch.object(main, "TEXT_MODELS", ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]), \
             patch.object(main, "_groq_disabled_until", 0.0):
            with self.assertRaises(HTTPException) as caught:
                await main.solve_questions(main.PageContent(
                    text="Is 1 < 2?\nQuestion format: select one answer.\nA. Yes\nB. No",
                    practice_type="mcq",
                    verify_answer=True,
                    require_answer_agreement=False,
                ))
        self.assertEqual(caught.exception.status_code, 422)
        self.assertEqual(caught.exception.detail["code"], "answer_unconfirmed")
        self.assertEqual([c.kwargs["model"] for c in groq_mock.await_args_list], ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"])

    async def test_auto_mode_preserves_trailing_options_beyond_text_limit(self):
        filler = "context " * 4000  # > 24000 chars
        text = "What is the answer?\n" + filler + "\nQuestion format: select one answer.\nA. Alpha\nB. TAIL_OPTION_MARKER"
        groq_mock = AsyncMock(return_value=json.dumps([{"type": "mcq", "answer": "Option B: TAIL_OPTION_MARKER"}]))
        with patch.object(main, "try_groq", groq_mock), patch.object(main, "TEXT_MODELS", ["openai/gpt-oss-120b"]):
            await main.solve_questions(main.PageContent(text=text, practice_type="auto"))
        sent = groq_mock.await_args.args[0][1]["content"]
        self.assertIn("What is the answer?", sent)
        self.assertIn("TAIL_OPTION_MARKER", sent)

    def test_clean_json_handles_deeply_nested_objects_and_final_think_option(self):
        nested = 'Here is the result:\n{"files":{"html":"<div></div>","css":"","javascript":"function f(){if(a){return 1;}}","meta":{"nested":{"ok":true}}}}\nDone.'
        parsed = json.loads(main.clean_json(nested))
        self.assertTrue(parsed[0]["files"]["meta"]["nested"]["ok"])

        think_only = "<think>Initially Option A: wrong looked plausible, then Option B: also wrong. Therefore the answer is Option C: 42.</think>"
        extracted = json.loads(main.clean_json(think_only))
        self.assertEqual(extracted[0]["answer"], "Option C: 42")

    def test_displayed_single_choices_and_non_python_string_ellipsis(self):
        choices = displayed_single_choices("Which number is prime?\nA. 4\nB. 7\nC. 9")
        self.assertEqual(choices, {"A": "4", "B": "7", "C": "9"})
        self.assertEqual(displayed_single_choices("Pick all:\nSelect ALL correct options.\nA. 1\nB. 2"), {})

        cpp_ok = json.dumps([{"type": "code", "language": "cpp", "approach": "Print status.",
                             "time_complexity": "O(1)", "space_complexity": "O(1)",
                             "code": '#include <iostream>\nint main() { std::cout << "Loading..."; return 0; }'}])
        validated = main.validate_code_results(cpp_ok, "cpp", require_code=True)
        self.assertIn("Loading...", validated)

        cpp_placeholder = json.dumps([{"type": "code", "language": "cpp", "approach": "Stub.",
                                       "time_complexity": "O(1)", "space_complexity": "O(1)",
                                       "code": "#include <iostream>\nint main() { ... return 0; }"}])
        with self.assertRaisesRegex(ValueError, "ellipsis"):
            main.validate_code_results(cpp_placeholder, "cpp", require_code=True)

    async def test_journal_trims_complete_syllabus_and_fails_closed_without_filler(self):
        captured = []

        async def bad_word_count(messages, **_kwargs):
            captured.append(json.loads(messages[1]["content"]))
            return json.dumps({k: "too short" for k in journal_module.SECTIONS})

        app = FastAPI()
        journal_module.register_journal(app, bad_word_count, None)
        endpoint = next(r.endpoint for r in app.routes if r.path == "/journal")
        with self.assertRaises(HTTPException) as caught:
            await endpoint(journal_module.JournalRequest(subject="Backend Development", number=1))
        self.assertEqual(caught.exception.status_code, 502)
        self.assertEqual(len(captured[0]["complete_syllabus"]), 10)
        self.assertTrue(all(len(v) <= 120 for v in captured[0]["complete_syllabus"].values()))

    async def test_telemetry_recorded_and_kev_disabled_by_default(self):
        with patch.dict(os.environ, {"KEV_API_URL": ""}, clear=False):
            self.assertFalse(main.kev_client.is_enabled())
            self.assertIsNone(await main.try_kev_mcq("What is 2+2?\nA. 3\nB. 4", "mcq"))
        self.assertEqual(sum(1 for r in main.app.routes if getattr(r, "path", None) == "/practice"), 1)
        self.assertEqual(sum(1 for r in main.app.routes if getattr(r, "path", None) == "/extension-release"), 1)

        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / "history.db"
            create = Mock(return_value=SimpleNamespace(
                choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content='{"answer":"4","uncertain":false}'))],
                usage=SimpleNamespace(prompt_tokens=11, completion_tokens=7),
            ))
            client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)), close=Mock())
            with patch.object(main, "HISTORY_DB_PATH", db_path), \
                 patch.object(main, "_groq_clients", [client]), \
                 patch.object(main, "_groq_key_cooldowns", {}), \
                 patch.object(main, "_groq_disabled_until", 0.0), \
                 patch.object(main, "TEXT_MODELS", ["openai/gpt-oss-120b"]):
                with TestClient(main.app) as http_client:
                    resp = http_client.post("/ask", json={"question": "2+2?"})
                    self.assertEqual(resp.status_code, 200)
                con = sqlite3.connect(db_path)
                cols = {row[1] for row in con.execute("PRAGMA table_info(scan_history)")}
                self.assertTrue({"latency_ms", "model", "prompt_tokens", "completion_tokens", "status_code", "error_code"}.issubset(cols))
                rows = con.execute("SELECT endpoint, latency_ms, model, prompt_tokens, completion_tokens, status_code, error_code FROM request_telemetry").fetchall()
                con.close()
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0][0], "/ask")
                self.assertGreaterEqual(rows[0][1], 0)
                self.assertEqual(rows[0][2], "openai/gpt-oss-120b")
                self.assertEqual((rows[0][3], rows[0][4], rows[0][5], rows[0][6]), (11, 7, 200, None))


if __name__ == "__main__":
    unittest.main()
