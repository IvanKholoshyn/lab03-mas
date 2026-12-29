"""Експеримент: команда агентів проти одного агента на тих самих запитах.

uv run python -m eval.run_experiment  -> eval/results.csv, eval/reports/,
eval/blind/ (перемішані звіти для сліпої оцінки).
"""

import asyncio
import csv
import json
import random
from pathlib import Path

from app.nodes import conflict_issues, question_issues, render_report
from run_cli import run_once, solo_state

HERE = Path(__file__).parent


def metrics(state: dict, result: dict) -> dict:
    """Детерміновані ознаки якості результату + вартість."""
    questions = (state.get("questions") or {}).get("questions", [])
    statements = state.get("statement_map") or {}
    conflicts = (state.get("conflicts") or {}).get("conflicts", [])
    return {
        "questions": len(questions),
        "format_issues": len(question_issues(questions)),
        "statements": len(statements),
        "conflicts": len(conflicts),
        "invalid_conflicts": len(conflict_issues(conflicts, statements)),
        "dropped_conflicts": state.get("dropped_conflicts", 0),
        "follow_ups": len((state.get("verdict") or {}).get("follow_ups", [])),
        "drafts": state.get("drafts", 1),
        "stop_reason": state.get("stop_reason", ""),
        "llm_calls": sum(result["llm_calls"].values()),
        "tokens": sum(result["tokens"].values()),
        "seconds": result["seconds"],
    }


def without_decision(report: str) -> str:
    """Прибирає все, що видає систему, перед сліпою оцінкою."""
    return report.split("\n## Рішення")[0] + "\n"


async def experiment(team, solo, requests: list[dict], pause: float = 20.0):
    rows, reports = [], {}
    for item in requests:
        for system, agent in (("team", team), ("solo", solo)):
            print(item["id"], system, "...", flush=True)
            result = await run_once(agent, item["request"])
            state = result["state"]
            if system == "solo":
                state = solo_state(state, item["request"])
            rows.append({"id": item["id"], "system": system, **metrics(state, result)})
            reports[item["id"], system] = state.get("report") or render_report(state)
            traces = HERE / "traces"
            traces.mkdir(exist_ok=True)
            (traces / f"{item['id']}_{system}.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8")
            await asyncio.sleep(pause)   # ліміти безкоштовного рівня
    return rows, reports


def save(rows: list[dict], reports: dict) -> None:
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    (HERE / "reports").mkdir(exist_ok=True)
    (HERE / "blind").mkdir(exist_ok=True)
    key, ids = {}, sorted({i for i, _ in reports})
    for item in ids:
        systems = ["team", "solo"]
        random.shuffle(systems)
        for letter, system in zip("AB", systems):
            (HERE / "reports" / f"{item}_{system}.md").write_text(
                reports[item, system], encoding="utf-8")
            (HERE / "blind" / f"{item}_{letter}.md").write_text(
                without_decision(reports[item, system]), encoding="utf-8")
            key[f"{item}_{letter}"] = system
    (HERE / "blind_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    (HERE / "scores.txt").write_text(
        "".join(f"{name}: \n" for name in sorted(key)), encoding="utf-8")


def main() -> None:
    from app.agent import build_model, build_workflow
    from app.baseline import build_solo_agent

    model = build_model()
    requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    rows, reports = asyncio.run(
        experiment(build_workflow(model), build_solo_agent(model), requests))
    save(rows, reports)
    for row in rows:
        print(row)
    print("Готово: eval/results.csv, eval/blind/, eval/scores.txt")


if __name__ == "__main__":
    main()
