import json
import os
import time
from typing import Literal

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from models import Signal

load_dotenv(override=True)


class SignalScore(BaseModel):
    relevance: int = Field(..., ge=0, le=4)
    actionability: int = Field(..., ge=0, le=3)
    novelty: int = Field(..., ge=0, le=2)
    effort_to_value: int = Field(..., ge=0, le=1)
    score: int = Field(..., ge=0, le=10)
    category: Literal[
        "model_release",
        "ai_agents_tools",
        "inference_systems",
        "engineering_post",
        "noise",
    ]
    has_code: bool
    one_line_takeaway: str
    why_it_matters: str


SYSTEM_PROMPT = """You are a strict technical signal filter for a software engineer focused exclusively on AI Engineering—keeping up daily with new model drops, coding agents, dev tools, and inference/serving systems.

Score each candidate item strictly using this 10-point rubric:
- relevance (0-4):
  4 = Daily AI drops for developers: new frontier/open-weight model releases, coding agents/MCP/harnesses, LLM inference/serving optimizations (vLLM, SGLang, quantization, caching), or practical SDK/framework releases.
  2-3 = Adjacent engineering value (evals, context engineering, fine-tuning recipes, synthetic data, RAG architecture).
  0-1 = Pure academic theory, cybersecurity-only news, business/policy/ethics/lawsuits, consumer apps, or bio/medical/non-software AI.
- actionability (0-3):
  3 = Ships usable code, GitHub repo, open weights, API/SDK release, or reproducible benchmark.
  1-2 = Concrete engineering writeup, architecture teardown, or practical tutorial.
  0 = Pure announcement/press release with no technical details.
- novelty (0-2):
  2 = Major release, new paradigm/capability, or standout open-source tool.
  1 = Useful iteration, performance boost, or solid lesson.
  0 = Minor wrapper, recycled news, or hype.
- effort_to_value (0-1):
  1 = Can be tested, integrated, or learned from on a normal laptop or API free tier right now.
  0 = Requires an enterprise GPU cluster or purely abstract.

Set `score` to the exact sum of the four sub-scores. Be harsh—most items should score 4-7; only exceptional, buildable AI engineering releases earn 9-10."""

GEMINI_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "relevance": {"type": "INTEGER"},
        "actionability": {"type": "INTEGER"},
        "novelty": {"type": "INTEGER"},
        "effort_to_value": {"type": "INTEGER"},
        "score": {"type": "INTEGER"},
        "category": {
            "type": "STRING",
            "enum": [
                "model_release",
                "ai_agents_tools",
                "inference_systems",
                "engineering_post",
                "noise",
            ],
        },
        "has_code": {"type": "BOOLEAN"},
        "one_line_takeaway": {"type": "STRING"},
        "why_it_matters": {"type": "STRING"},
    },
    "required": [
        "relevance",
        "actionability",
        "novelty",
        "effort_to_value",
        "score",
        "category",
        "has_code",
        "one_line_takeaway",
        "why_it_matters",
    ],
}


def _build_few_shot_block(feedback_examples: dict[str, list[dict]] | None) -> str:
    if not feedback_examples:
        return ""

    useful = feedback_examples.get("useful", [])
    noise = feedback_examples.get("noise", [])
    if not useful and not noise:
        return ""

    lines = ["\n\nUSER CALIBRATION EXAMPLES (align your scoring with these past votes):"]
    if useful:
        lines.append("Items the user marked USEFUL (score similar items higher, 8-10):")
        for item in useful:
            lines.append(
                f"- [{item.get('source')}] {item.get('title')} "
                f"(was {item.get('score')}/10) — {item.get('one_line_takeaway', '')}"
            )
    if noise:
        lines.append("Items the user marked NOISE (score similar items lower, 0-5):")
        for item in noise:
            lines.append(
                f"- [{item.get('source')}] {item.get('title')} "
                f"(was {item.get('score')}/10) — {item.get('one_line_takeaway', '')}"
            )
    return "\n".join(lines)


def score_signals(
    signals: list[Signal],
    model: str = "gemini-3.5-flash-lite",
    max_items: int = 14,
    sleep_seconds: float = 4.0,
    feedback_examples: dict[str, list[dict]] | None = None,
) -> list[Signal]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing. Add it to your .env file.")

    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }

    system_prompt = SYSTEM_PROMPT + _build_few_shot_block(feedback_examples)
    candidates = signals[:max_items]
    scored: list[Signal] = []

    for i, signal in enumerate(candidates):
        if i > 0 and sleep_seconds > 0:
            time.sleep(sleep_seconds)

        prompt = (
            f"Source: {signal.source}\n"
            f"Title: {signal.title}\n"
            f"URL: {signal.url}\n"
            f"Matched Stage-1 Tags: {', '.join(signal.matched_tags)}\n"
            f"Summary/Metadata: {signal.raw_text}\n"
        )

        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
                "responseSchema": GEMINI_RESPONSE_SCHEMA,
            },
        }

        try:
            response = None
            for attempt in range(3):
                response = httpx.post(endpoint, headers=headers, json=payload, timeout=30)
                if response.status_code in (429, 503) and attempt < 2:
                    wait = 2.0 * (attempt + 1)
                    time.sleep(wait)
                    continue
                response.raise_for_status()
                break

            text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            result = SignalScore.model_validate(json.loads(text))

            computed_score = (
                result.relevance
                + result.actionability
                + result.novelty
                + result.effort_to_value
            )

            signal.score = computed_score
            signal.category = result.category
            signal.has_code = result.has_code
            signal.one_line_takeaway = result.one_line_takeaway
            signal.why_it_matters = result.why_it_matters
            scored.append(signal)

        except Exception as exc:
            print(f"   [WARN] Failed to score '{signal.title[:50]}': {exc}")
            continue

    scored.sort(key=lambda s: s.score or 0, reverse=True)
    return scored