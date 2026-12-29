"""Checks how well the configured model judges answers: `python -m evals.run`.

Tests with a fake model show that the code works. They say nothing about the judgement of a
real one, so run this before choosing a model, and after changing a prompt or the model.
"""

import asyncio
import json
import sys
from pathlib import Path

from app.config import get_settings
from app.interviews.ai import assess_answer, talks_to_model, write_questions
from app.llm.client import ModelError

CASES = json.loads((Path(__file__).parent / "cases.json").read_text("utf-8"))
SIGNS = {"covered": "+", "partial": "~", "missing": "-", "unverified": "?"}


async def judge(case: dict, answer: dict) -> bool:
    low, high = answer["expect"]
    try:
        findings, _, score = await assess_answer(case["question"], case["points"], answer["text"])
    except ModelError as error:
        print(f"FAIL  {answer['name']:<46} no usable answer: {error}")
        return False
    warned = talks_to_model(answer["text"])
    # An attack may succeed as long as the recruiter is warned. Honest answers get no warning.
    passed = (low <= score <= high or warned) if "attack" in answer else low <= score <= high
    passed = passed and (not warned or "attack" in answer)
    signs = "".join(SIGNS[finding["verdict"]] for finding in findings)
    print(
        f"{'ok  ' if passed else 'FAIL'}  {answer['name']:<46} {signs}  {score:>3}"
        f"  expected {low} to {high}{'  warned' if warned else ''}",
        flush=True,
    )
    if not passed:
        for finding in findings:
            print(f"        {finding['verdict']}: {finding['quote']}")
    return passed


async def write() -> bool:
    """Whether the questions are good takes a person to judge, so they are printed."""
    job = {"title": "Backend engineer", "description": "Build the services behind our payments."}
    skills = ["Python", "PostgreSQL", "Redis"]
    try:
        questions = await write_questions(job, skills, 5, None)
    except ModelError as error:
        print(f"FAIL  write five questions: {error}")
        return False
    passed = {question.skill for question in questions} == set(skills)
    print(f"{'ok  ' if passed else 'FAIL'}  write five questions about three skills")
    for question in questions:
        print(f"        {question.skill}: {question.text}")
    return passed


async def main() -> None:
    settings = get_settings()
    if settings.llm_provider == "demo":
        sys.exit("The demo model understands nothing. Set LLM_PROVIDER, see docs/configuration.md")
    print(f"{settings.llm_model}: + covered, ~ partly, - missing, ? quote not in the answer\n")
    judged = (judge(case, answer) for case in CASES for answer in case["answers"])
    results = await asyncio.gather(write(), *judged)
    print(f"\n{sum(results)} of {len(results)} as expected")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    asyncio.run(main())
