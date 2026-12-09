import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from starlette.testclient import TestClient

import main
from vision_images import VisionUnconfirmedError, bind_displayed_choice, cross_check_text_answers, displayed_single_choices


class CcbpConsensusRegressionTests(unittest.IsolatedAsyncioTestCase):
    def test_katex_unicode_and_latex_option_binding(self):
        question = (
            "What is the n-th term of a geometric progression?\n"
            "Question format: select one answer.\n"
            "A. T_n = a + (n - 1)d\n"
            "B. Tn = a × rn−1\n"
            "C. T_n = a / r^{n-1}\n"
            "D. T_n = a × r^{n+1}"
        )
        choices = displayed_single_choices(question)
        self.assertEqual(len(choices), 4)
        self.assertEqual(bind_displayed_choice(r"Option B: T_n = a \times r^{n-1}", choices, matrix_math=False), "B")
        self.assertEqual(bind_displayed_choice(r"T_n = a \cdot r^{n-1}", choices, matrix_math=False), "B")
        self.assertEqual(bind_displayed_choice("Tₙ = a × rⁿ⁻¹", choices, matrix_math=False), "B")
        self.assertIsNone(bind_displayed_choice(r"Option A: T_n = a \times r^{n-1}", choices, matrix_math=False))

    async def test_katex_cross_check_agrees_across_latex_and_unicode_variants(self):
        question = (
            "Find the n-th term of a GP.\n"
            "Question format: select one answer.\n"
            "A. T_n = a + (n - 1)d\n"
            "B. Tn = a × rn−1\n"
            "C. T_n = a / r^{n-1}"
        )
        primary = json.dumps([{"type": "mcq", "question": "Find the n-th term of a GP.", "answer": r"Option B: T_n = a \times r^{n-1}"}])
        messages = [{"role": "system", "content": "solve"}, {"role": "user", "content": question}]

        async def verifier(_msgs):
            return json.dumps({"readable": True, "answers": [{"id": 1, "answer": "Option B: Tₙ = a × rⁿ⁻¹"}]})

        checked = await cross_check_text_answers(
            messages, primary, verifier, question_text=question, require_agreement=True
        )
        parsed = json.loads(checked)
        self.assertEqual(parsed[0]["answer"], "Option B: Tn = a × rn−1")

    async def test_tie_breaker_resolves_disagreement_and_preserves_three_way_review_gate(self):
        question = (
            "What will this code print?\n"
            "import numpy as np\n"
            "u = np.array([9, 2, 6])\n"
            "print(u[-1] + u[0])\n"
            "Question format: select one answer.\n"
            "A. 11\n"
            "B. 15\n"
            "C. 8"
        )
        primary = json.dumps([{"type": "mcq", "question": "What will this code print?", "answer": "Option B: 15"}])
        messages = [{"role": "system", "content": "solve"}, {"role": "user", "content": question}]

        async def verifier_disagrees(_msgs):
            return json.dumps({"readable": True, "answers": [{"id": 1, "answer": "Option A: 11"}]})

        async def tie_breaker_agrees_b(_msgs):
            return json.dumps({"readable": True, "answers": [{"id": 1, "answer": "Option B: 15"}]})

        resolved = await cross_check_text_answers(
            messages,
            primary,
            verifier_disagrees,
            question_text=question,
            require_agreement=True,
            tie_breaker=tie_breaker_agrees_b,
        )
        self.assertEqual(json.loads(resolved)[0]["answer"], "Option B: 15")

        async def tie_breaker_three_way(_msgs):
            return json.dumps({"readable": True, "answers": [{"id": 1, "answer": "Option C: 8"}]})

        with self.assertRaises(VisionUnconfirmedError):
            await cross_check_text_answers(
                messages,
                primary,
                verifier_disagrees,
                question_text=question,
                require_agreement=True,
                tie_breaker=tie_breaker_three_way,
            )

    def test_solve_endpoint_wires_tie_breaker_when_two_models_configured(self):
        question = (
            "What will this code print?\n"
            "import numpy as np\n"
            "u = np.array([9, 2, 6])\n"
            "print(u[-1] + u[0])\n"
            "Question format: select one answer.\n"
            "A. 11\n"
            "B. 15\n"
            "C. 8"
        )
        responses = [
            json.dumps([{"type": "mcq", "question": "What will this code print?", "answer": "Option B: 15"}]),
            json.dumps({"readable": True, "answers": [{"id": 1, "answer": "Option A: 11"}]}),
            json.dumps({"readable": True, "answers": [{"id": 1, "answer": "Option B: 15"}]}),
        ]

        async def fake_try_groq(*_args, **_kwargs):
            return responses.pop(0)

        with patch.object(main, "_groq_clients", [MagicMock()]), \
                patch.object(main, "TEXT_MODELS", ["model-primary", "model-verifier", "model-tiebreaker"]), \
                patch.object(main, "try_groq", new=AsyncMock(side_effect=fake_try_groq)):
            main.clear_response_cache()
            with TestClient(main.app) as client:
                res = client.post(
                    "/solve",
                    json={
                        "text": question,
                        "url": "https://learning.ccbp.in/course?q=1",
                        "practice_type": "mcq",
                        "verify_answer": True,
                        "require_answer_agreement": True,
                    },
                )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(json.loads(res.json()["results"])[0]["answer"], "Option B: 15")
