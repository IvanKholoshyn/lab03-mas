"""Модульні тести детермінованих функцій."""

from app.nodes import conflict_issues, number_statements, question_issues
from tests.fixtures import CUSTOMER, QUESTIONS, USER


def test_open_questions_pass():
    assert question_issues(QUESTIONS["questions"]) == []


def test_closed_and_duplicate_questions_are_reported():
    issues = question_issues(["Чи є пошук?", "Як шукати?", "Як шукати?", "Що далі", "Хто?"])
    text = " ".join(issues)
    assert "закрите" in text and "повторювані" in text and "знаком питання" in text


def test_statements_get_identifiers():
    assert list(number_statements(USER, CUSTOMER)) == ["U1", "C1"]


def test_conflict_must_reference_two_statements():
    statements = {"U1": "a", "C1": "b"}
    assert conflict_issues([{"statement_a": "U1", "statement_b": "C1"}], statements) == []
    assert conflict_issues([{"statement_a": "U1", "statement_b": "U1"}], statements)
    assert conflict_issues([{"statement_a": "U1", "statement_b": "C7"}], statements)
