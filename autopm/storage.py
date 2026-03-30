import json
from datetime import datetime


def load_data(ctx) -> dict:
    try:
        return json.loads(ctx.data_file.read_text(encoding="utf-8"))
    except Exception:
        return {"sprints": [], "velocity_history": []}


def save_data(ctx, data: dict) -> None:
    ctx.data_file.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def get_velocity(ctx) -> int:
    data = load_data(ctx)
    history = data.get("velocity_history", [])
    if history:
        sample = history[-4:]
        return round(sum(sample) / len(sample))
    return 20


def get_current_sprint(data: dict):
    active = [s for s in data.get("sprints", []) if s.get("status") == "in-progress"]
    return active[-1] if active else None


def sprint_commit_count(ctx, sprint: dict) -> int:
    if not ctx.local_repo:
        return 0
    try:
        since = datetime.fromisoformat(sprint["start"])
        return len(list(ctx.local_repo.iter_commits(since=since)))
    except Exception:
        return 0
