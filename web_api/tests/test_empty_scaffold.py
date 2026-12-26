import os

from fastapi.testclient import TestClient

from web_api.main import app
from web_api.tests.test_integration import build_signed_init_data


def test_new_student_can_browse_empty_subjects():
    client = TestClient(app)
    user = {"id": 12930451, "first_name": "Тест"}
    init = build_signed_init_data(os.environ["BOT_TOKEN"], user)
    auth = client.post("/api/v1/auth/telegram", json={"init_data": init})
    assert auth.status_code == 200
    headers = {"Authorization": f"Bearer {auth.json()['session_token']}"}

    def get(path):
        response = client.get("/api/v1/" + path, headers=headers)
        assert response.status_code == 200, (path, response.text)
        return response.json()

    subjects = get("subjects")
    assert len(subjects) == 11
    for subject in subjects:
        assert subject["total_items"] == 0
        detail = get(f"subjects/{subject['id']}")
        assert detail["sections"]
        for section in detail["sections"]:
            items = get(f"subjects/{subject['id']}/sections/{section['id']}")
            assert section["item_count"] == 0
            assert not items.get("items") and not items.get("groups")

    assert get("anatomy/exam/parts") == []
    assert get("histology/exam/tests")["questions"] == []
    assert get("histology/exam/theory") == []
    assert get("subscriptions/catalog")["plans"] == []
    assert get("study-preview")["histology"] is None


def test_empty_catalog_cannot_create_an_invoice():
    client = TestClient(app)
    init = build_signed_init_data(os.environ["BOT_TOKEN"], {"id": 12930452, "first_name": "Тест"})
    auth = client.post("/api/v1/auth/telegram", json={"init_data": init})
    assert auth.status_code == 200
    headers = {"Authorization": f"Bearer {auth.json()['session_token']}"}
    invoice = client.post("/api/v1/subscriptions/invoice", json={"tier_id": 21}, headers=headers)
    assert invoice.status_code == 409
