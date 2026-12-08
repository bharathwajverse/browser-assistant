"""Offline tests for the opt-in TypeSafe System One (Kev) router client."""

import json
import os
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx

import kev_client
import main


class KevClientConfigTests(unittest.TestCase):
    def test_disabled_by_default_when_kev_api_url_unset(self):
        with patch.dict(os.environ, {"KEV_API_URL": "", "KEV_API_KEY": ""}, clear=False):
            cfg = kev_client.load_kev_config()
            self.assertFalse(cfg.enabled)
            self.assertEqual(cfg.model, "kev-latest")
            self.assertAlmostEqual(cfg.confidence_threshold, 0.75)

    def test_threshold_is_clamped_and_url_normalized(self):
        with patch.dict(
            os.environ,
            {
                "KEV_API_URL": "http://127.0.0.1:8080/",
                "KEV_API_KEY": "kev-secret-token",
                "KEV_MODEL": "kev-custom",
                "KEV_CONFIDENCE_THRESHOLD": "1.5",
            },
            clear=False,
        ):
            cfg = kev_client.load_kev_config()
            self.assertTrue(cfg.enabled)
            self.assertEqual(cfg.api_url, "http://127.0.0.1:8080")
            self.assertEqual(cfg.model, "kev-custom")
            self.assertEqual(cfg.confidence_threshold, 1.0)


class KevClientRequestTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_client_makes_zero_http_calls(self):
        cfg = kev_client.KevConfig(api_url="", api_key="", model="kev-latest", confidence_threshold=0.75)
        with patch.object(kev_client.httpx, "AsyncClient") as client_cls:
            res = await kev_client.classify_mcq(
                context="What is 2+2?",
                question="What is 2+2?",
                choices={"A": "3", "B": "4"},
                config=cfg,
            )
        self.assertIsNone(res)
        client_cls.assert_not_called()

    async def test_choice_classification_hits_systemone_and_parses_confidence(self):
        cfg = kev_client.KevConfig(
            api_url="http://127.0.0.1:8080",
            api_key="kev-secret-123",
            model="kev-latest",
            confidence_threshold=0.75,
        )
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["url"] = str(request.url)
            captured["auth"] = request.headers.get("authorization")
            captured["body"] = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                200,
                json={
                    "model": "kev-latest",
                    "answers": {
                        "mcq": {
                            "type": "choice",
                            "choice": "B",
                            "probabilities": {"A": 0.08, "B": 0.92},
                        }
                    },
                    "latency_ms": 42,
                },
            )

        transport = httpx.MockTransport(handler)
        res = await kev_client.classify_mcq(
            context="What is 2+2?\nA. 3\nB. 4",
            question="What is 2+2?",
            choices={"A": "3", "B": "4"},
            config=cfg,
            transport=transport,
        )
        self.assertIsNotNone(res)
        self.assertEqual(captured["url"], "http://127.0.0.1:8080/v1/systemone")
        self.assertEqual(captured["auth"], "Bearer kev-secret-123")
        self.assertEqual(captured["body"]["model"], "kev-latest")
        self.assertEqual(captured["body"]["questions"]["mcq"]["type"], "choice")
        self.assertEqual(captured["body"]["questions"]["mcq"]["criteria"], {"A": "3", "B": "4"})
        self.assertEqual(res.letter, "B")
        self.assertEqual(res.option_text, "4")
        self.assertAlmostEqual(res.confidence, 0.92)
        self.assertEqual(res.latency_ms, 42)

    async def test_noul_classification_uses_noul_question_type(self):
        cfg = kev_client.KevConfig(
            api_url="http://127.0.0.1:8080",
            api_key="",
            model="kev-latest",
            confidence_threshold=0.7,
        )
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["body"] = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                200,
                json={
                    "model": "kev-latest",
                    "answers": {
                        "gate": {
                            "type": "noul",
                            "noul": True,
                            "probabilities": {"true": 0.88, "false": 0.12},
                        }
                    },
                    "latency_ms": 19,
                },
            )

        res = await kev_client.classify_noul(
            state="User clicked scan on coding page",
            instructions="Is this a coding question?",
            config=cfg,
            transport=httpx.MockTransport(handler),
        )
        self.assertEqual(captured["body"]["questions"]["gate"]["type"], "noul")
        self.assertTrue(res)

    async def test_low_confidence_or_http_errors_fall_back_cleanly(self):
        cfg = kev_client.KevConfig(
            api_url="http://127.0.0.1:8080",
            api_key="kev-secret-xyz",
            model="kev-latest",
            confidence_threshold=0.80,
        )
        low_conf = httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={
                    "model": "kev-latest",
                    "answers": {"mcq": {"type": "choice", "choice": "A", "probabilities": {"A": 0.55, "B": 0.45}}},
                },
            )
        )
        self.assertIsNone(
            await kev_client.classify_mcq(
                context="Q",
                question="Q",
                choices={"A": "one", "B": "two"},
                config=cfg,
                transport=low_conf,
            )
        )
        truncated = httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={
                    "model": "kev-latest",
                    "truncated": True,
                    "answers": {"mcq": {"type": "choice", "choice": "A", "probabilities": {"A": 0.99}}},
                },
            )
        )
        self.assertIsNone(
            await kev_client.classify_mcq(
                context="Q",
                question="Q",
                choices={"A": "one", "B": "two"},
                config=cfg,
                transport=truncated,
            )
        )
        for status in (401, 422, 500, 503):
            err_transport = httpx.MockTransport(lambda _req, s=status: httpx.Response(s, text="fail kev-secret-xyz"))
            res = await kev_client.classify_mcq(
                context="Q",
                question="Q",
                choices={"A": "one", "B": "two"},
                config=cfg,
                transport=err_transport,
            )
            self.assertIsNone(res)

    async def test_solve_questions_uses_kev_when_opted_in_and_falls_back_to_groq(self):
        text = "Which HTTP method is idempotent?\nQuestion format: select one answer.\nA. POST\nB. PUT"
        kev_hit = kev_client.KevChoiceResult(
            letter="B", option_text="PUT", confidence=0.94, model="kev-latest", latency_ms=15
        )
        with patch.object(main, "try_kev_mcq", AsyncMock(return_value=kev_hit)), \
             patch.object(main, "try_groq", AsyncMock()) as groq:
            res = await main.solve_questions(main.PageContent(
                text=text, url="https://example.test", practice_type="mcq", verify_answer=False,
            ))
        self.assertIn("kev", res["provider"].lower())
        self.assertEqual(json.loads(res["results"])[0]["answer"], "Option B: PUT")
        groq.assert_not_awaited()

        groq_reply = json.dumps([{"type": "mcq", "answer": "Option B: PUT"}])
        with patch.object(main, "try_kev_mcq", AsyncMock(return_value=None)), \
             patch.object(main, "try_groq", AsyncMock(return_value=groq_reply)) as groq:
            res = await main.solve_questions(main.PageContent(
                text=text, url="https://example.test", practice_type="mcq", verify_answer=False,
            ))
        self.assertIn("groq", res["provider"].lower())
        groq.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
