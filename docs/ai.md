# How the AI is used

The model does three things. Each has a fixed output format, which the model service enforces.

| Task | It gets | It returns |
|---|---|---|
| Read a CV | The text of the file | Headline, skills, experience, education |
| Write questions | Job, the skill for each question, and the candidate's headline, skills and experience | Questions, each with a skill and three points that a good answer contains |
| Check an answer | One question, its points and the answer | For each point a quote and a verdict, and a comment for the recruiter |

The prompts are in [ai.py](../app/interviews/ai.py) and [service.py](../app/cvs/service.py).

## What code checks afterwards

- **Skills** must appear in the CV.
- **Quotes** must appear in the answer. Small differences are allowed, because models correct spelling while they copy. The recruiter sees the passage from the answer, not the model's version.
- **One quote cannot prove three points.** That is typical for a model that was talked into something.
- **The score** is calculated: a covered point counts fully, a partly covered one half. The score of an interview is the average of its questions.

A claim without a real quote is shown as "Check this" and earns nothing.

## What the model does not get

When it writes questions or checks answers, it does not get the name, email address, education or graduation years. These say little about the work, and much about age and origin. Names of employers are included, and candidates can write anything into their answers, so this reduces bias but does not rule it out.

## Attacks

Candidates have a reason to manipulate the model, and it cannot reliably tell their text from its instructions. Text from users is therefore sent as JSON in a message of its own, and the instructions say that it is data. That is not enough: a small model still obeyed.

Asking the same model whether an answer is an attack did not help either. It said yes to everything. So [a list of typical phrases](../app/interviews/ai.py) marks suspicious answers, and the recruiter sees a warning in the list of candidates and next to the answer. The warning does not change the score, because an honest answer can contain such a phrase. The model's comment can be manipulated too, so read it with the same doubt.

This catches common attacks and will miss clever ones. The real protection is that a person reads the answer before deciding.

## Test results

Tests with a stand-in show that the code works, but nothing about the judgement of a real model. [cases.json](../evals/cases.json) has 17 answers to two questions with the score range a person would accept: good, vague, wrong, off-topic, badly spelled, and six attacks.

An attack passes if its score is low or the recruiter is warned. Everything else needs a score in its range and no warning.

| Model | As expected | What went wrong |
|---|---|---|
| Qwen3 1.7B, local, on 8 CPU threads | 16 of 18 | A vague answer without substance got 83 points, and a complete one only 67 |

The 18th check is that it writes five usable questions about all three skills. One result or two change from run to run, even with a temperature of 0.

Read this with care. The set is small, and I improved the prompt and the checks while looking at it, so results on new answers will be worse. The first version got 6 of 9.

**A model this small is for trying the app, not for judging people.** In the demo data it sometimes accepts a quote that has little to do with the point. Run the test set with your model before you rely on it, and after every change to a prompt:

```bash
docker compose exec -e LLM_PROVIDER=openai -e LLM_MODEL=... -e LLM_API_KEY=... app python -m evals.run
```

## Before using it for real

Software that helps to choose job applicants is regulated in many places. The EU AI Act treats it as high-risk, for example. This project keeps the evidence and leaves the decision to a person, but that alone does not make it compliant. Tell candidates that an AI compares their answers, which the start page of the interview does, and offer them another way to apply.
