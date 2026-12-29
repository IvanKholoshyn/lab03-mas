"""Тести оркестрації графа на підмінній моделі."""

import asyncio

from app.agent import build_workflow
from app.nodes import MAX_CONFLICT_ATTEMPTS, MAX_DRAFTS
from run_cli import run_once
from tests.fixtures import (
    APPROVE,
    BAD_CONFLICT,
    CLOSED,
    CONFLICT,
    CUSTOMER,
    QUESTIONS,
    REQUEST,
    REVISE,
    USER,
)
from tests.scripted import ScriptedLlm

DESIGNER = "You design interview questions"
DETECTOR = "You detect conflicts"
LEAD = "You are the lead analyst"


def run(designer=(QUESTIONS,), detector=(CONFLICT,), lead=(APPROVE,), request=REQUEST):
    model = ScriptedLlm(model="scripted", script={
        DESIGNER: list(designer), "END USER": [USER], "BUSINESS CUSTOMER": [CUSTOMER],
        DETECTOR: list(detector), LEAD: list(lead)})
    model.calls = []
    return asyncio.run(run_once(build_workflow(model), request)), model


def test_approved_on_first_round():
    result, model = run()
    state = result["state"]
    assert state["stop_reason"] == "approved" and state["drafts"] == 1
    assert "U1 ↔ C1" in state["report"]
    assert len(model.calls) == 5


def test_revise_loop_then_approve():
    result, model = run(lead=(REVISE, APPROVE))
    assert result["state"]["drafts"] == 2
    assert model.calls.count(DESIGNER) == 2
    assert model.calls.count("END USER") == 2


def test_loop_is_bounded():
    result, model = run(lead=(REVISE,))
    assert result["state"]["stop_reason"] == "max_drafts"
    assert model.calls.count(LEAD) == MAX_DRAFTS


def test_closed_question_goes_back_to_author():
    result, model = run(designer=(CLOSED, QUESTIONS))
    assert model.calls[:2] == [DESIGNER, DESIGNER]
    assert result["state"]["stop_reason"] == "approved"


def test_invalid_conflict_goes_back_to_detector():
    result, model = run(detector=(BAD_CONFLICT, CONFLICT))
    assert model.calls.count(DETECTOR) == 2
    assert result["state"]["conflicts"]["conflicts"][0]["statement_b"] == "C1"


def test_invalid_conflict_is_dropped_after_limit():
    result, model = run(detector=(BAD_CONFLICT,))
    assert model.calls.count(DETECTOR) == MAX_CONFLICT_ATTEMPTS
    assert result["state"]["conflicts"]["conflicts"] == []
    assert result["state"]["dropped_conflicts"] == 1


def test_short_request_is_rejected_without_llm():
    result, model = run(request="запис")
    assert model.calls == []
    assert any("Запит відхилено" in r["text"] for r in result["trace"])
