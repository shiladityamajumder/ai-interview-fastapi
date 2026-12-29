"""Stands in for a language model, so the app can be tried and tested without one.

It follows simple rules and understands nothing. Production refuses to start with it.
"""

import re
from collections import Counter
from typing import Any

from pydantic import BaseModel

SKILLS = (
    "Python", "FastAPI", "Django", "PostgreSQL", "Redis", "Docker", "Kubernetes", "AWS",
    "JavaScript", "TypeScript", "React", "Go", "Java", "SQL", "Git", "Linux", "Kafka",
)  # fmt: skip

QUESTIONS = (
    (
        "Tell me about a project where you used {skill}. What was hard about it?",
        ("Describes a specific project", "Names a concrete difficulty", "Says how it was solved"),
    ),
    (
        "How do you test and debug code that uses {skill}?",
        ("Mentions automated tests", "Describes how to find the cause", "Gives an example"),
    ),
    (
        "When would {skill} be the wrong choice, and what would you use instead?",
        ("Names a real limitation", "Suggests an alternative", "Explains the trade-off"),
    ),
)


class DemoModel:
    async def generate[T: BaseModel](
        self, purpose: str, instructions: str, data: dict[str, Any], result: type[T]
    ) -> T:
        answer = getattr(self, f"_{purpose}")(data)
        return result.model_validate(answer)

    def _parse_cv(self, data: dict[str, Any]) -> dict[str, Any]:
        words = set(re.findall(r"[a-z]+", data["cv"].lower()))
        return {
            "headline": "Read in demo mode",
            "skills": [skill for skill in SKILLS if skill.lower() in words],
            "experience": [],
            "education": [],
        }

    def _write_questions(self, data: dict[str, Any]) -> dict[str, Any]:
        questions: dict[str, Any] = {}
        asked: Counter[str] = Counter()
        for name, skill in data["questions"].items():
            text, points = QUESTIONS[asked[skill] % len(QUESTIONS)]
            text = text.format(skill=skill)
            if asked[skill] >= len(QUESTIONS):
                text = f"{asked[skill] + 1}. Once more, with another example: {text}"
            asked[skill] += 1
            questions[name] = {"skill": skill, "text": text, "points": points}
        return questions

    def _assess_answer(self, data: dict[str, Any]) -> dict[str, Any]:
        """Give one point for every 12 words, quoting the sentence that starts there."""
        sentences = [s.strip() for s in re.split(r"[.!?\n]+", data["answer"]) if len(s.split()) > 3]
        findings = []
        for number, _ in enumerate(data["points"]):
            quote = sentences[number] if number < len(sentences) else ""
            verdict = (
                "missing" if not quote else "covered" if len(quote.split()) > 11 else "partial"
            )
            findings.append({"point": number + 1, "verdict": verdict, "quote": quote})
        return {"findings": findings, "feedback": "Demo mode: scored by length, not by content."}
