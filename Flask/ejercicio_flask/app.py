import json
from pathlib import Path
from threading import Lock

from flask import Flask, request

app = Flask(__name__)
TASKS_FILE = Path(__file__).with_name("tasks.json")
FILE_LOCK = Lock()
STATUSES = ("Pending", "In Progress", "Completed")


def load_tasks():
    if not TASKS_FILE.exists():
        return []
    with TASKS_FILE.open(encoding="utf-8") as file:
        tasks = json.load(file)
    if not isinstance(tasks, list):
        raise ValueError("Expected a list of tasks.")
    return tasks


def save_tasks(tasks):
    # Replace the original file only after writing the complete list.
    temporary_file = TASKS_FILE.with_suffix(".tmp")
    with temporary_file.open("w", encoding="utf-8") as file:
        json.dump(tasks, file, indent=4, ensure_ascii=False)
    temporary_file.replace(TASKS_FILE)


def validate_task(task):
    if type(task.get("id")) is not int or task["id"] <= 0:
        return "ID must be a positive integer."

    for field in ("title", "description", "status"):
        value = task.get(field)
        if not isinstance(value, str) or not value.strip():
            return f"{field.capitalize()} must be a non-empty string."

    if task["status"] not in STATUSES:
        return "Status must be Pending, In Progress or Completed."

    if set(task) - {"id", "title", "description", "status"}:
        return "Unknown task field."
    return None


@app.errorhandler(OSError)
@app.errorhandler(ValueError)
def storage_error(error):
    app.logger.exception("Task storage error")
    return {"error": "Could not read or save tasks."}, 500


@app.get("/tasks")
def get_tasks():
    tasks = load_tasks()
    status = request.args.get("status")
    if status is not None:
        if status not in STATUSES:
            return {"error": "Invalid status filter."}, 400
        tasks = [task for task in tasks if task["status"] == status]
    return tasks, 200


@app.post("/tasks")
def create_task():
    with FILE_LOCK:
        tasks = load_tasks()
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return {"error": "A JSON object is required."}, 400

        error = validate_task(data)
        if error:
            return {"error": error}, 400

        if any(task["id"] == data["id"] for task in tasks):
            return {"error": "Task ID already exists."}, 409

        tasks.append(data)
        save_tasks(tasks)
        return data, 201


@app.put("/tasks/<int:task_id>")
def replace_task(task_id):
    def build_replacement(current, data):
        return {"id": current["id"], **data}

    return apply_task_update(task_id, build_replacement)


@app.patch("/tasks/<int:task_id>")
def patch_task(task_id):
    def merge_changes(current, data):
        return {**current, **data}

    return apply_task_update(task_id, merge_changes)


def apply_task_update(task_id, build_task):
    with FILE_LOCK:
        tasks = load_tasks()
        for index, task in enumerate(tasks):
            if task["id"] != task_id:
                continue

            data = request.get_json(silent=True)
            if not isinstance(data, dict) or not data:
                return {"error": "A non-empty JSON object is required."}, 400

            if "id" in data and (type(data["id"]) is not int or data["id"] != task_id):
                return {"error": "Task ID cannot be changed."}, 400

            updated = build_task(task, data)
            error = validate_task(updated)
            if error:
                return {"error": error}, 400

            tasks[index] = updated
            save_tasks(tasks)
            return updated, 200

        return {"error": "Task not found."}, 404


@app.delete("/tasks/<int:task_id>")
def delete_task(task_id):
    with FILE_LOCK:
        tasks = load_tasks()
        for task in tasks:
            if task["id"] == task_id:
                tasks.remove(task)
                save_tasks(tasks)
                return "", 204
        return {"error": "Task not found."}, 404


if __name__ == "__main__":
    app.run()
