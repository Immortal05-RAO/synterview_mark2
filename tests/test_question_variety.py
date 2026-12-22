import uuid

from fastapi.testclient import TestClient

from src.app import app
from src.config import settings
from src.database import SessionLocal
from src.models.interview import Question
from src.services.question_bank import QUESTION_BANK, get_fallback_questions

CHOSEN = QUESTION_BANK["Software Engineer"]["Medium"]["Technical"]


def texts(questions):
    return [q["text"] for q in questions]


def pick(asked=None, count=5, kind="Technical"):
    return texts(get_fallback_questions("Software Engineer", "Medium", kind, count, asked))


def test_first_interview_uses_the_chosen_level_in_varying_order():
    runs = [pick() for _ in range(30)]
    assert all(sorted(run) == sorted(texts(CHOSEN)) for run in runs)
    assert len({tuple(run) for run in runs}) > 1


def test_second_interview_brings_new_questions():
    first = pick()
    assert not set(first) & set(pick(asked=first))


def test_when_everything_was_asked_the_oldest_come_back_first():
    every = []
    for _ in range(10):
        new = [t for t in pick(asked=every, count=3) if t not in every]
        if not new:
            break
        every += new
    assert pick(asked=every, count=3) == every[:3]


def test_count_is_met_without_duplicates_and_introduction_opens():
    for role in QUESTION_BANK:
        for kind in ("Technical", "Behavioral", "Mixed"):
            chosen = get_fallback_questions(role, "Medium", kind, 10)
            assert len(texts(chosen)) == len(set(texts(chosen))) > 0
            categories = [q["category"] for q in chosen]
            if "Introduction" in categories:
                assert categories[0] == "Introduction"


def test_a_browsers_next_interview_skips_what_it_was_asked(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "fallback")
    client, headers = TestClient(app), {"X-Client-Id": str(uuid.uuid4())}
    setup = {"role": "Software Engineer", "experience": "Fresher", "difficulty": "Medium",
             "interviewType": "Technical", "numberOfQuestions": 5}

    def interview_questions():
        interview_id = client.post("/api/interviews", headers=headers, json=setup).json()["interview"]["id"]
        client.post(f"/api/interviews/{interview_id}/start", headers=headers)
        return interview_id

    def stored(interview_id):
        with SessionLocal() as db:
            return {q.text for q in db.query(Question).filter(Question.interview_id == interview_id)}

    first = stored(interview_questions())
    second = stored(interview_questions())
    assert len(first) == len(second) == 5
    assert not first & second
