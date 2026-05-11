"""Lightweight grounding eval — LLM-as-judge over a small ground-truth set.

For 1-day MVP we use 5 cases. The harness is structured so that adding cases
is just appending to `eval_cases.json`; production wiring runs this nightly +
emits to Phoenix/Langfuse.
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from ..config import settings
from ..core import get_logger
from ..core.schemas import EvalCase, EvalResult
from ..orchestrator import run_query
from ..tools import get_llm, safe_json_parse

logger = get_logger(__name__)


JUDGE_SYSTEM = (
    "You are a strict grounding judge. Given a user query and a model's "
    "retrieved diary excerpts, score how well the retrieval is grounded "
    "in the actual diaries."
)
JUDGE_USER_TEMPLATE = """用户查询: {query}

模型检索到的日记片段（top-3）：
{retrieved}

请按 0-3 分打分（0=完全不相关或幻觉，3=高度相关且确实回答了查询），仅输出 JSON：
{{"score": 0-3, "reasoning": "<一句解释>"}}"""


def precision_at_3(retrieved: list[str], expected: list[str]) -> float:
    if not retrieved:
        return 0.0
    top = set(retrieved[:3])
    return len(top & set(expected)) / max(min(3, len(retrieved)), 1)


def evaluate_one(case: EvalCase, user_id: str, pet_id: str) -> EvalResult:
    result = run_query(user_id, pet_id, case.query)
    final = result.get("final", [])
    retrieved_diary_ids = [c.get("diary_id") for c in final if c.get("diary_id")]

    p3 = precision_at_3(retrieved_diary_ids, case.expected_diary_ids)

    body = "\n\n".join(
        f"[{i + 1}] (diary_id={c.get('diary_id')}, date={(c.get('metadata') or {}).get('date', '')}) {c.get('text', '')[:280]}"
        for i, c in enumerate(final)
    ) or "（无）"
    judge_raw = get_llm().complete(
        system=JUDGE_SYSTEM,
        user=JUDGE_USER_TEMPLATE.format(query=case.query, retrieved=body),
        max_tokens=200,
        temperature=0.0,
        json_mode=True,
    )
    judge = safe_json_parse(judge_raw)
    score = float(judge.get("score", 0)) if isinstance(judge, dict) else 0.0
    reasoning = judge.get("reasoning", "") if isinstance(judge, dict) else ""

    return EvalResult(
        query=case.query,
        retrieved_diary_ids=retrieved_diary_ids,
        precision_at_3=p3,
        grounding_score=score,
        grounding_explanation=reasoning,
    )


def run_evals(cases_path: Path | str | None = None) -> dict:
    cases_path = Path(cases_path or (settings.seed_path / "eval_cases.json"))
    raw = json.loads(cases_path.read_text(encoding="utf-8"))
    cases = [EvalCase.model_validate(r) for r in raw]

    results: list[EvalResult] = []
    t0 = time.time()
    for case in cases:
        try:
            results.append(
                evaluate_one(case, settings.default_user_id, settings.default_pet_id)
            )
        except Exception as e:
            logger.warning("eval_case_failed", query=case.query, error=str(e))

    elapsed = time.time() - t0
    summary = {
        "n_cases": len(results),
        "avg_precision_at_3": (
            sum(r.precision_at_3 for r in results) / len(results) if results else 0.0
        ),
        "avg_grounding_score": (
            sum(r.grounding_score for r in results) / len(results) if results else 0.0
        ),
        "elapsed_sec": round(elapsed, 2),
        "timestamp": datetime.utcnow().isoformat(),
        "results": [r.model_dump() for r in results],
    }

    out_dir = settings.eval_output
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"eval_{int(time.time())}.json"
    out_file.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("evals_written", path=str(out_file), **{k: summary[k] for k in ("avg_precision_at_3", "avg_grounding_score")})
    return summary


if __name__ == "__main__":
    from ..core import setup_logging

    setup_logging()
    summary = run_evals()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
