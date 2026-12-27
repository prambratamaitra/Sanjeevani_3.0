"""Evaluate Sanjeevani 3.x pgvector RAG across 200 stratified queries (no comparison)."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys
import time

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.session import AsyncSessionLocal  # noqa: E402
from app.services.emergency_triage import detect_emergency  # noqa: E402
from app.services.rag_pipeline import run_rag_symptom_pipeline  # noqa: E402


async def run_rag_with_retry(db, query: str, max_retries: int = 4):
    delay = 5.0
    for attempt in range(max_retries):
        try:
            return await run_rag_symptom_pipeline(db, query)
        except Exception as exc:
            msg = str(exc).lower()
            if attempt == max_retries - 1 or not (
                "429" in msg or "503" in msg or "unavailable" in msg or "resource_exhausted" in msg
            ):
                raise
            await asyncio.sleep(delay)
            delay = min(delay * 2.0, 30.0)


async def main() -> None:
    queries_path = BACKEND_ROOT / "tests" / "eval_200_queries.json"
    out_path = BACKEND_ROOT / "tests" / "eval_200_results.json"

    cases = json.loads(queries_path.read_text(encoding="utf-8"))
    by_cat: dict[str, dict[str, float | int]] = {}
    rows = []
    total_hits = 0

    async with AsyncSessionLocal() as db:
        for idx, case in enumerate(cases):
            cat = case["category"]
            by_cat.setdefault(cat, {"total": 0, "hits": 0, "latency_ms_sum": 0.0})
            by_cat[cat]["total"] += 1
            expected = case.get("expected_disease")

            t0 = time.perf_counter()
            if cat == "emergency":
                flagged = bool(detect_emergency(case["query"]))
                ok = flagged
                top1 = "EMERGENCY_FLAGGED" if flagged else "MISSED"
                top5 = [top1]
            else:
                res = await run_rag_with_retry(db, case["query"])
                top5 = [c.record.disease for c in res.matched_conditions[:5]]
                top1 = top5[0] if top5 else None
                if expected is None:
                    ok = len(top5) == 0
                else:
                    ok = any(d.lower() == expected.lower() for d in top5)
                if idx < len(cases) - 1:
                    await asyncio.sleep(4.2)

            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            by_cat[cat]["latency_ms_sum"] += latency_ms
            if ok:
                total_hits += 1
                by_cat[cat]["hits"] += 1

            rows.append(
                {
                    "id": case["id"],
                    "category": cat,
                    "query": case["query"],
                    "expected": expected,
                    "ok": ok,
                    "top1": top1,
                    "latency_ms": latency_ms,
                }
            )
            print(f"[{idx + 1}/{len(cases)}] {cat:10s} | ok={ok} ({top1}) | {latency_ms} ms", flush=True)

            if (idx + 1) % 10 == 0 or idx == len(cases) - 1:
                summary_cats = {
                    k: {
                        "total": int(v["total"]),
                        "hits": int(v["hits"]),
                        "pct": round(100.0 * v["hits"] / v["total"], 1) if v["total"] else 0.0,
                        "avg_latency_ms": round(v["latency_ms_sum"] / v["total"], 1) if v["total"] else 0.0,
                    }
                    for k, v in by_cat.items()
                }
                payload = {
                    "overall": {
                        "total": len(rows),
                        "hits": total_hits,
                        "pct": round(100.0 * total_hits / len(rows), 1),
                    },
                    "by_category": summary_cats,
                    "rows": rows,
                }
                out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== SUMMARY ===")
    print(json.dumps(payload["overall"], indent=2))
    print(json.dumps(payload["by_category"], indent=2))


if __name__ == "__main__":
    asyncio.run(main())