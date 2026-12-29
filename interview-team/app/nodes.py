"""Детерміновані вузли графа: перевірки і маршрутизація без LLM."""

import re

from google.adk import Context, Event

MAX_DRAFTS = 3              # скільки разів можна переписати список запитань
MAX_CONFLICT_ATTEMPTS = 2   # скільки разів детектор може відповісти
MAX_REQUEST_CHARS = 2000
CLOSED_START = re.compile(r"^\s*(чи|is|are|do|does|can|will)\b", re.IGNORECASE)


def as_text(node_input) -> str:
    """Перше повідомлення графа надходить як types.Content, а не рядок."""
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


def intake(ctx: Context, node_input) -> Event:
    """Перевіряє опис функції і готує стан."""
    text = as_text(node_input).strip()
    ctx.state["drafts"] = 0
    ctx.state["conflict_attempts"] = 0
    ctx.state["feedback"] = ""
    ctx.state["conflict_feedback"] = ""
    ctx.state["format_issues"] = []
    if len(text) < 15:
        return Event(route="reject", output="Опишіть функцію щонайменше одним реченням.")
    if len(text) > MAX_REQUEST_CHARS:
        return Event(route="reject",
                     output=f"Запит довший за {MAX_REQUEST_CHARS} символів; скоротіть його.")
    ctx.state["request"] = text
    return Event(route="ok", output=text)


def question_issues(questions: list[str]) -> list[str]:
    """Перевірка запитань кодом: кількість, відкритість, повтори."""
    issues = []
    if not 5 <= len(questions) <= 8:
        issues.append(f"Потрібно 5-8 запитань, отримано {len(questions)}.")
    for i, question in enumerate(questions, 1):
        if not question.strip().endswith("?"):
            issues.append(f"Запитання {i} не закінчується знаком питання.")
        if CLOSED_START.match(question):
            issues.append(f"Запитання {i} закрите (відповідь так/ні).")
    if len({q.strip().lower() for q in questions}) != len(questions):
        issues.append("Є повторювані запитання.")
    return issues


def format_check(ctx: Context, node_input) -> Event:
    """Guardrail: невалідні запитання повертаються автору без витрат на інших агентів."""
    ctx.state["drafts"] = ctx.state.get("drafts", 0) + 1
    issues = question_issues((node_input or {}).get("questions", []))
    if issues and ctx.state["drafts"] < MAX_DRAFTS:
        ctx.state["feedback"] = "Виправ запитання: " + " ".join(issues)
        return Event(route="fix", output=issues)
    ctx.state["format_issues"] = issues
    ctx.state["conflict_attempts"] = 0
    ctx.state["conflict_feedback"] = ""
    return Event(route="ok", output=node_input)


def number_statements(user: dict, customer: dict) -> dict[str, str]:
    """Присвоює твердженням ідентифікатори U1.., C1.. ."""
    result = {}
    for prefix, answers in (("U", user), ("C", customer)):
        for i, item in enumerate((answers or {}).get("statements", []), 1):
            result[f"{prefix}{i}"] = item["text"]
    return result


def collect(ctx: Context, node_input) -> Event:
    statements = number_statements(ctx.state.get("user_answers"),
                                   ctx.state.get("customer_answers"))
    ctx.state["statement_map"] = statements
    listing = "\n".join(f"{key}: {text}" for key, text in statements.items())
    ctx.state["statements"] = listing
    return Event(output=listing)


def conflict_issues(conflicts: list[dict], statements: dict) -> list[str]:
    """Кожен конфлікт має посилатися на два різні наявні твердження."""
    issues = []
    for i, conflict in enumerate(conflicts, 1):
        a, b = conflict.get("statement_a", ""), conflict.get("statement_b", "")
        unknown = [x for x in (a, b) if x not in statements]
        if unknown:
            issues.append(f"Конфлікт {i}: немає твердження {', '.join(unknown)}.")
        elif a == b:
            issues.append(f"Конфлікт {i}: двічі вказано те саме твердження {a}.")
    return issues


def conflict_check(ctx: Context, node_input) -> Event:
    ctx.state["conflict_attempts"] = ctx.state.get("conflict_attempts", 0) + 1
    conflicts = (node_input or {}).get("conflicts", [])
    statements = ctx.state.get("statement_map", {})
    issues = conflict_issues(conflicts, statements)
    if issues and ctx.state["conflict_attempts"] < MAX_CONFLICT_ATTEMPTS:
        ctx.state["conflict_feedback"] = " ".join(issues)
        return Event(route="fix", output=issues)
    # після останньої спроби некоректні конфлікти відкидаємо
    valid = [c for c in conflicts if not conflict_issues([c], statements)]
    ctx.state["conflicts"] = {"conflicts": valid}
    ctx.state["dropped_conflicts"] = len(conflicts) - len(valid)
    return Event(route="ok", output={"conflicts": valid})


def gate(ctx: Context, node_input) -> Event:
    """Рішення керівника + ліміт ітерацій -> куди йти далі."""
    verdict = node_input or {}
    if verdict.get("decision") == "APPROVE":
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output=verdict)
    if ctx.state.get("drafts", 0) >= MAX_DRAFTS:
        ctx.state["stop_reason"] = "max_drafts"
        return Event(route="publish", output=verdict)
    ctx.state["feedback"] = "; ".join(verdict.get("comments", []))
    return Event(route="revise", output=verdict)


def render_report(state: dict) -> str:
    """Збирає підсумковий Markdown зі стану сесії."""
    questions = (state.get("questions") or {}).get("questions", [])
    statements = state.get("statement_map") or {}
    conflicts = (state.get("conflicts") or {}).get("conflicts", [])
    verdict = state.get("verdict") or {}
    lines = ["# План інтерв'ю", "", f"Функція: {state.get('request', '')}", "",
             "## Запитання",
             *[f"{i}. {q}" for i, q in enumerate(questions, 1)], "",
             "## Твердження стейкхолдерів (змодельовані)",
             *[f"- **{k}**: {v}" for k, v in statements.items()], "",
             "## Конфлікти",
             *[f"- {c['statement_a']} ↔ {c['statement_b']}: {c['description']}"
               for c in conflicts]]
    if not conflicts:
        lines.append("Конфліктів не виявлено.")
    lines += ["", "## Уточнювальні запитання",
              *[f"- {q}" for q in verdict.get("follow_ups", [])],
              "", "## Рішення",
              f"{verdict.get('decision', '?')} після {state.get('drafts', 0)} чернеток "
              f"(причина зупинки: {state.get('stop_reason', '?')})."]
    if verdict.get("decision") != "APPROVE" and verdict.get("comments"):
        lines += ["", "Невиконані зауваження:", *[f"- {c}" for c in verdict["comments"]]]
    if state.get("format_issues"):
        lines += ["", "Порушення формату:", *[f"- {i}" for i in state["format_issues"]]]
    return "\n".join(lines)


def publish(ctx: Context, node_input) -> Event:
    report = render_report(ctx.state.to_dict())
    ctx.state["report"] = report
    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    return Event(message=f"Запит відхилено: {node_input}", output=None)
