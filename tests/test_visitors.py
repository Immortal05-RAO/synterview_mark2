import uuid

from fastapi.testclient import TestClient
from src.app import app

client = TestClient(app)

SETUP = {"role": "Software Engineer", "experience": "Fresher", "difficulty": "Easy",
         "interviewType": "Technical", "numberOfQuestions": 1}


def browser():
    return {"X-Client-Id": str(uuid.uuid4())}


def test_interviews_work_without_an_account():
    mine = browser()
    created = client.post("/api/interviews", headers=mine, json=SETUP)
    assert created.status_code == 201
    listed = client.get("/api/interviews", headers=mine).json()["interviews"]
    assert [i["id"] for i in listed] == [created.json()["interview"]["id"]]


def test_one_browser_cannot_see_or_delete_anothers_interview():
    mine, theirs = browser(), browser()
    interview_id = client.post("/api/interviews", headers=mine, json=SETUP).json()["interview"]["id"]

    assert client.get("/api/interviews", headers=theirs).json()["interviews"] == []
    assert client.get(f"/api/interviews/{interview_id}", headers=theirs).status_code == 404
    assert client.delete(f"/api/interviews/{interview_id}", headers=theirs).status_code == 404
    assert client.get(f"/api/interviews/{interview_id}", headers=mine).status_code == 200


def test_missing_or_malformed_browser_id_is_rejected():
    assert client.get("/api/interviews").status_code == 400
    assert client.get("/api/interviews", headers={"X-Client-Id": "short"}).status_code == 400


def test_login_endpoints_are_gone():
    for path in ("register", "login", "refresh", "logout"):
        assert client.post(f"/api/auth/{path}", json={}).status_code == 404
