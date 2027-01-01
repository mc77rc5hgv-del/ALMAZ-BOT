import os

from fastapi.testclient import TestClient

from web_api import bot_state
from web_api.main import app
from web_api.tests.test_integration import build_signed_init_data


def test_new_student_can_browse_subjects_and_take_chemistry_tests():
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
        assert subject["total_items"] == (411 if subject["id"] == "chemistry" else 0)
        detail = get(f"subjects/{subject['id']}")
        assert detail["sections"]
        for section in detail["sections"]:
            items = get(f"subjects/{subject['id']}/sections/{section['id']}")
            if subject["id"] == "chemistry" and section["id"] == "tests":
                assert section["item_count"] == 313
                assert [group["item_count"] for group in items["groups"]] == [49, 58, 37, 41, 68, 37, 23]
            elif subject["id"] == "chemistry" and section["id"] == "tasks":
                assert section["item_count"] == 98
                assert len(items["groups"]) == 8
            else:
                assert section["item_count"] == 0
                assert not items.get("items") and not items.get("groups")

    group = get("subjects/chemistry/sections/tests/groups/thermodynamics-kinetics")
    assert group["title"] == "Термодинамика и кинетика"
    assert len(group["items"]) == 49 and group["start_item_id"] == "1-1"
    legacy = get("subjects/chemistry/sections/tests/groups/1-61")
    assert legacy["id"] == "solutions-ph-buffers" and legacy["start_item_id"] == "1-61"
    assert legacy["items"][0]["id"] == "1-50"
    material = get("materials/chemistry/tests/1-1")
    assert material["quiz"]["prompt"].startswith("Термодинамическая система")
    assert material["quiz"]["options"] == ["открытой", "закрытой", "изолированной", "гомогенной", "гетерогенной"]
    assert material["quiz"]["labels"] == ["A", "B", "C", "D", "E"]
    assert material["quiz"]["gradable"] and "correct_indices" not in material["quiz"]
    assert material["next_id"] == "1-2"
    assert material["media"] == []
    assert get("materials/chemistry/tests/1-75")["next_id"] == "2-1"
    assert get("materials/chemistry/tests/3-123")["next_id"] == "3-147"
    illustrated = get("materials/chemistry/tests/3-41")
    assert illustrated["quiz"]["prompt"] == "Какому соединению соответствует структурная формула?"
    image = client.get("/api/v1/materials/chemistry/tests/3-41/media/0", headers=headers)
    assert image.status_code == 200 and image.content.startswith(b"\xff\xd8")
    for selected, correct in ((0, False), (4, True)):
        response = client.post("/api/v1/materials/chemistry/tests/1-1/answer", headers=headers,
                               json={"selected_index": selected})
        assert response.status_code == 200
        assert response.json() == {"correct": correct, "correct_index": 4, "correct_indices": [4]}
    revised = (
        ("1-19", 2, "ΔG"),
        ("1-72", 1, "25%"),
        ("3-130", 2, "2 и 4 (α и γ)"),
        ("3-137", 1, "пирролидин"),
    )
    for question_id, selected, expected_option in revised:
        path = f"materials/chemistry/tests/{question_id}"
        quiz = get(path)["quiz"]
        assert quiz["gradable"] and quiz["options"][selected] == expected_option
        response = client.post(f"/api/v1/{path}/answer", headers=headers, json={"selected_index": selected})
        assert response.status_code == 200 and response.json()["correct"]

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


def test_public_chemistry_quiz_is_available_without_full_subject_access(monkeypatch):
    tb = bot_state.get_bot_module()
    monkeypatch.setattr(tb, "ACTIVE_SUBSCRIPTION_TIERS", {21})
    client = TestClient(app)
    init = build_signed_init_data(os.environ["BOT_TOKEN"], {"id": 12930453, "first_name": "Тест"})
    auth = client.post("/api/v1/auth/telegram", json={"init_data": init})
    assert auth.status_code == 200
    headers = {"Authorization": f"Bearer {auth.json()['session_token']}"}

    def get(path):
        return client.get(f"/api/v1/{path}", headers=headers)

    access = get("access/chemistry").json()
    assert access["subscription_required"] and not access["can_open_subject"]
    assert access["public_section_ids"] == ["tests", "tasks"]
    assert get("subjects/chemistry/sections/theory").status_code == 403
    assert get("subjects/biology/sections/tickets").status_code == 403

    topics = get("subjects/chemistry/sections/tests")
    assert topics.status_code == 200
    groups = topics.json()["groups"]
    assert len(groups) == 7 and all(not group["locked"] for group in groups)
    assert sum(group["item_count"] for group in groups) == 313
    for group in groups:
        assert get(f"subjects/chemistry/sections/tests/groups/{group['id']}").status_code == 200
    assert get("materials/chemistry/tests/1-1").status_code == 200
    assert get("materials/chemistry/tests/3-41/media/0").status_code == 200
    answer = client.post("/api/v1/materials/chemistry/tests/1-1/answer",
                         headers=headers, json={"selected_index": 4})
    assert answer.status_code == 200 and answer.json()["correct"]

    section = get("subjects/chemistry/sections/tasks")
    assert section.status_code == 200
    task_groups = section.json()["groups"]
    assert len(task_groups) == 8 and all(not group["locked"] for group in task_groups)
    numbers = []
    illustrated = set()
    for theme in task_groups:
        group = get(f"subjects/chemistry/sections/tasks/groups/{theme['id']}")
        assert group.status_code == 200
        reference, *tasks = group.json()["items"]
        html = get(f"materials/chemistry/tasks/{reference['id']}").json()["content_html"]
        assert "<h3>Формулы и правила</h3>" in html and "<h3>Алгоритм</h3>" in html
        for item in tasks:
            number = int(item["id"].split("_")[1])
            numbers.append(number)
            material = get(f"materials/chemistry/tasks/{item['id']}")
            assert material.status_code == 200
            payload = material.json()
            html = payload["content_html"]
            for heading in ("Условие", "Формулы и правила", "Алгоритм", "Решение", "Ответ", "Проверка результата"):
                assert f"<h3>{heading}</h3>" in html
            for index, media in enumerate(payload["media"]):
                image = get(f"materials/chemistry/tasks/{item['id']}/media/{index}")
                assert media["caption"] and image.status_code == 200 and image.content.startswith(b"\x89PNG")
                illustrated.add(number)
            if number == 80:
                assert "+0,245 В" in html and "https://doi.org/10.1021/jacs.5b08291" in html
    assert sorted(numbers) == list(range(1, 91))
    assert illustrated == {1, 9, 13, 15, 21, 26, 30, 39, 42, 50, 57, 62, 69, 79, 85, 86, 87, 88, 89}
