import io
import uuid

import pytest
from fastapi.testclient import TestClient

from src.app import app
from src.config import settings
from src.services import speech_provider
from src.services.nlp_service import lexical_analysis, rule_based_follow_up
from src.services.speech_service import calculate_speech_metrics

client = TestClient(app)
QUESTION = "How do indexing and B-trees speed up database query performance?"


@pytest.fixture(autouse=True)
def no_models(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "fallback")
    monkeypatch.setattr(settings, "SEMANTIC_SIMILARITY", False)


def words(*spans):
    return [{"start": a, "end": b, "word": "x"} for a, b in spans]


def start_interview():
    headers = {"X-Client-Id": str(uuid.uuid4())}
    interview_id = client.post("/api/interviews", headers=headers, json={
        "role": "Software Engineer", "experience": "Fresher", "difficulty": "Medium",
        "interviewType": "Technical", "numberOfQuestions": 1,
    }).json()["interview"]["id"]
    question = client.post(f"/api/interviews/{interview_id}/start", headers=headers).json()["question"]
    return headers, interview_id, question


def test_pauses_are_gaps_between_words_and_not_between_recordings():
    clips = [words((0.0, 0.5), (0.6, 1.0), (2.0, 2.4)), words((0.0, 0.4), (3.4, 4.0))]
    metrics = calculate_speech_metrics("one two three four five", clips, 8.0)
    assert metrics["pause_count"] == 2
    assert metrics["long_pause_count"] == 1
    assert metrics["longest_pause_seconds"] == 3.0
    assert metrics["average_pause_seconds"] == 2.0


def test_follow_up_is_built_from_what_was_said():
    said = "An index is a separate sorted structure so the engine avoids scanning every row, using pointers."
    assert "You mentioned" in rule_based_follow_up(QUESTION, said)
    assert "didn't hear you talk about" in rule_based_follow_up(QUESTION, "Not much to say")


def test_lexical_level_finds_terms_and_structure():
    result = lexical_analysis(QUESTION, "Indexes help because a query can skip rows. For example, a B tree.")
    assert "indexing" in result["coveredTerms"] and "database" in result["missedTerms"]
    assert result["sentences"] == 2
    assert {"reason", "example"} <= set(result["structureCues"])


def test_follow_up_endpoint_and_analysis_are_kept_in_the_report():
    headers, interview_id, question = start_interview()
    answer = "An index is a sorted structure that lets the engine find rows without scanning the whole table."
    follow_up = client.post(f"/api/interviews/{interview_id}/follow-up", headers=headers,
                            json={"questionId": question["id"], "answer": answer}).json()["followUp"]
    assert follow_up.endswith("?")

    evaluation = client.post(f"/api/interviews/{interview_id}/answer", headers=headers, json={
        "questionId": question["id"], "answer": answer + " It costs extra writes.", "followUp": follow_up,
    }).json()["evaluation"]
    assert evaluation["source"] == "rules" and evaluation["relevance"] and evaluation["clarityObservations"]
    assert "overallScore" not in evaluation and "confidenceScore" not in evaluation

    report = client.get(f"/api/interviews/{interview_id}/report", headers=headers).json()["report"]
    assert report["questionResults"][0]["followUp"] == follow_up
    assert report["questionResults"][0]["evaluation"]["lexical"]["words"] > 10


def test_both_recordings_of_an_answer_are_transcribed(monkeypatch):
    class Stub:
        calls = 0

        async def transcribe_audio(self, path):
            Stub.calls += 1
            return {"transcript": f"part {Stub.calls} about indexes", "duration_seconds": 5.0,
                    "words": words((0.0, 0.3), (1.3, 1.6))}

    monkeypatch.setattr("src.routes.interviews.get_speech_provider", lambda: Stub())
    headers, interview_id, question = start_interview()
    body = client.post(
        f"/api/interviews/{interview_id}/answer", headers=headers,
        data={"questionId": question["id"], "answer": "browser text", "followUp": "Why?"},
        files=[("audio", ("a.webm", io.BytesIO(b"0" * 100), "audio/webm")),
               ("audio", ("b.webm", io.BytesIO(b"0" * 100), "audio/webm"))],
    ).json()
    assert body["transcript"] == "part 1 about indexes part 2 about indexes"
    assert body["speechMetrics"]["durationSeconds"] == 10.0
    assert body["speechMetrics"]["pauseCount"] == 2
