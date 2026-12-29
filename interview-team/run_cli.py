"""Запуск системи з термінала зі збереженням звіту і трасування.

uv run python run_cli.py "опис функції" [--mode team|solo]
"""

import argparse
import asyncio
import json
import time
from collections import defaultdict
from pathlib import Path

from google.adk import Workflow
from google.adk.runners import InMemoryRunner
from google.genai import types

from app.nodes import number_statements, render_report

APP_NAME = "interview_team"


async def run_once(agent, request: str) -> dict:
    """Виконує агента або граф один раз і повертає стан, трасування і метрики."""
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id="student")
    trace, calls, tokens = [], defaultdict(int), defaultdict(int)
    started = time.perf_counter()
    message = types.Content(role="user", parts=[types.Part(text=request)])
    async for event in runner.run_async(user_id="student", session_id=session.id,
                                        new_message=message):
        text = ""
        if event.content and event.content.parts:
            text = "".join(p.text or "" for p in event.content.parts)
        route = event.actions.route if event.actions else None
        # Події вузлів-функцій мають автором сам граф; їх не рахуємо як виклики LLM
        from_model = text and event.author != "user" and not (
            isinstance(agent, Workflow) and event.author == agent.name)
        if event.usage_metadata or from_model:
            calls[event.author] += 1
        if event.usage_metadata:
            tokens[event.author] += event.usage_metadata.total_token_count or 0
        node = (event.node_info.path or "") if event.node_info else ""
        trace.append({"t": round(time.perf_counter() - started, 2), "author": event.author,
                      "node": node.split("/")[-1], "route": route, "text": text[:300]})
    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id="student", session_id=session.id)
    return {"state": dict(session.state), "trace": trace, "llm_calls": dict(calls),
            "tokens": dict(tokens), "seconds": round(time.perf_counter() - started, 2)}


def solo_state(state: dict, request: str) -> dict:
    """Приводить результат одного агента до того самого вигляду, що й у команди."""
    solo = dict(state.get("solo") or {})
    solo["statement_map"] = number_statements(solo.get("user_answers"),
                                              solo.get("customer_answers"))
    solo.update(request=request, drafts=1, stop_reason="single call")
    return solo


def main() -> None:
    from app.agent import build_model, build_workflow
    from app.baseline import build_solo_agent

    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument("--mode", choices=["team", "solo"], default="team")
    args = parser.parse_args()

    build = {"team": build_workflow, "solo": build_solo_agent}[args.mode]
    result = asyncio.run(run_once(build(build_model()), args.request))
    state = result["state"]
    if args.mode == "solo":
        state = solo_state(state, args.request)
    report = state.get("report") or render_report(state)
    print(report)
    print("\nМАРШРУТ:")
    for step in result["trace"]:
        print(f"{step['t']:>7}s  {step['author']:<22}{step['node']:<24}{step['route'] or ''}")
    print(f"\n[{args.mode}] LLM calls: {result['llm_calls']}, "
          f"tokens: {sum(result['tokens'].values())}, time: {result['seconds']} s")

    out = Path("runs") / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.mode}_report.md").write_text(report, encoding="utf-8")
    (out / f"{args.mode}_trace.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"saved: {out}")


if __name__ == "__main__":
    main()
