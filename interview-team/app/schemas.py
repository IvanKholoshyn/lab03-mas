"""Контракти даних між агентами: кожен агент повертає JSON за схемою."""

from typing import Literal

from pydantic import BaseModel, Field


class Questions(BaseModel):
    questions: list[str] = Field(description="Open interview questions, each ends with '?'")


class Statement(BaseModel):
    text: str = Field(description="One short statement about what the stakeholder needs")
    question: int = Field(ge=1, description="Number of the question it answers")


class Answers(BaseModel):
    statements: list[Statement] = Field(description="Statements of the stakeholder")


class Conflict(BaseModel):
    statement_a: str = Field(description="Identifier of the first statement, e.g. U1")
    statement_b: str = Field(description="Identifier of the second statement, e.g. C2")
    description: str = Field(description="Why the two statements contradict each other")


class Conflicts(BaseModel):
    conflicts: list[Conflict] = Field(description="Contradictions between statements")


class Verdict(BaseModel):
    decision: Literal["APPROVE", "REVISE"]
    comments: list[str] = Field(description="What the question designer must change")
    follow_ups: list[str] = Field(description="Questions that help to resolve the conflicts")
