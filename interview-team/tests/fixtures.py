"""Готові відповіді агентів для тестів."""

REQUEST = "Студент записується на консультацію до викладача."

QUESTIONS = {"questions": [
    "Хто записується на консультацію?",
    "Як студент обирає час?",
    "Що відбувається, якщо викладач скасовує консультацію?",
    "Які обмеження має кількість записів?",
    "Які дані про студента бачить викладач?",
]}
CLOSED = {"questions": ["Чи потрібен запис?"]}
USER = {"statements": [{"text": "Хочу скасувати запис будь-коли", "question": 3}]}
CUSTOMER = {"statements": [{"text": "Скасування лише за добу", "question": 3}]}
CONFLICT = {"conflicts": [{"statement_a": "U1", "statement_b": "C1",
                           "description": "різні умови скасування"}]}
BAD_CONFLICT = {"conflicts": [{"statement_a": "U1", "statement_b": "C9",
                               "description": "немає такого твердження"}]}
APPROVE = {"decision": "APPROVE", "comments": [], "follow_ups": ["Який строк скасування?"]}
REVISE = {"decision": "REVISE", "comments": ["додай запитання про безпеку"], "follow_ups": []}
