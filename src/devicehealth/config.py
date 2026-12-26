import json
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DeviceHealthAI"
DB = HOME / "database/devicehealth.db"


@dataclass(frozen=True)
class Policy:
    cpu_pct: int = 90
    memory_pct: int = 90
    free_pct: int = 10
    consecutive: int = 3
    stale_minutes: int = 45
    json_days: int = 30
    database_days: int = 180
    log_days: int = 30


def load_policy(path):
    policy = (
        Policy(**json.loads(path.read_text(encoding="utf-8-sig")))
        if path.exists()
        else Policy()
    )
    for key, value in vars(policy).items():
        if (
            type(value) is not int
            or value < 1
            or (key.endswith("_pct") and value > 100)
        ):
            raise ValueError("Invalid policy setting")
    return policy


def private_target(path):
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("Select a private destination outside this checkout")
    return path


DEFAULT = load_policy(HOME / "policy.json")
