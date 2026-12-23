import json

import pytest

import app

TASK = {"id": 1, "title": "Study Flask", "description": "Practice routes", "status": "Pending"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "TASKS_FILE", tmp_path / "tasks.json")
    app.TASKS_FILE.write_text("[]", encoding="utf-8")
    return app.app.test_client()


def stored_tasks():
    return json.loads(app.TASKS_FILE.read_text(encoding="utf-8"))


def test_crud(client):
    assert client.get("/tasks").json == []
    assert client.post("/tasks", json=TASK).status_code == 201
    assert stored_tasks() == [TASK]
    assert client.get("/tasks").json == [TASK]

    changes = {"status": "In Progress"}
    assert client.patch("/tasks/1", json=changes).status_code == 200
    assert stored_tasks() == [{**TASK, **changes}]

    replacement = {"title": "Review", "description": "Run tests", "status": "Completed"}
    assert client.put("/tasks/1", json=replacement).status_code == 200
    assert stored_tasks() == [{"id": 1, **replacement}]
    assert client.delete("/tasks/1").status_code == 204
    assert stored_tasks() == []


def test_filter_and_reload(client):
    assert client.get("/tasks").json == []
    second = {**TASK, "id": 2, "status": "In Progress"}
    app.TASKS_FILE.write_text(json.dumps([TASK, second]), encoding="utf-8")
    assert client.get("/tasks?status=In%20Progress").json == [second]
    assert client.get("/tasks?status=Completed").json == []
    assert client.get("/tasks?status=Unknown").status_code == 400
    assert stored_tasks() == [TASK, second]


def test_duplicate(client):
    client.post("/tasks", json=TASK)
    assert client.post("/tasks", json={**TASK, "title": "New"}).status_code == 409
    assert stored_tasks() == [TASK]


@pytest.mark.parametrize("field", TASK)
def test_missing_field(client, field):
    data = TASK.copy()
    del data[field]
    assert client.post("/tasks", json=data).status_code == 400
    assert stored_tasks() == []


@pytest.mark.parametrize("changes", [
    {"id": True}, {"id": 0}, {"id": "1"}, {"title": "  "},
    {"description": ""}, {"description": None}, {"status": "Done"},
    {"status": ""}, {"status": []}, {"extra": 1},
])
def test_invalid_fields(client, changes):
    assert client.post("/tasks", json={**TASK, **changes}).status_code == 400
    assert stored_tasks() == []
    client.post("/tasks", json=TASK)
    assert client.patch("/tasks/1", json=changes).status_code == 400
    assert stored_tasks() == [TASK]


def test_update_rules(client):
    client.post("/tasks", json=TASK)
    assert client.put("/tasks/1", json={"status": "Completed"}).status_code == 400
    assert client.patch("/tasks/1", json={"id": 2}).status_code == 400
    assert stored_tasks() == [TASK]


def test_missing_task(client):
    assert client.put("/tasks/9", json=TASK).status_code == 404
    assert client.delete("/tasks/9").status_code == 404


def test_invalid_body(client):
    assert client.post("/tasks", json=[]).status_code == 400
    assert client.post("/tasks", data="{", content_type="application/json").status_code == 400
    assert stored_tasks() == []


def test_damaged_file(client):
    app.TASKS_FILE.write_text("[", encoding="utf-8")
    assert client.post("/tasks", json=TASK).status_code == 500
    assert app.TASKS_FILE.read_text(encoding="utf-8") == "["


def test_same_body_requires_patch_for_partial_update(client):
    client.post("/tasks", json=TASK)
    changes = {"status": "Completed"}
    assert client.put("/tasks/1", json=changes).status_code == 400
    assert stored_tasks() == [TASK]
    assert client.patch("/tasks/1", json=changes).status_code == 200
    assert stored_tasks() == [{**TASK, **changes}]


@pytest.mark.parametrize("method", ["PUT", "PATCH"])
def test_update_cannot_reassign_id(client, method):
    client.post("/tasks", json=TASK)
    response = client.open("/tasks/1", method=method, json={**TASK, "id": 2})
    assert response.status_code == 400
    assert stored_tasks() == [TASK]
