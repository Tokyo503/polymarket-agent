"""Virtual portfolio stored in a JSON file."""
import json
import os
from datetime import datetime, timezone

import config


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load():
    if os.path.exists(config.STATE_FILE):
        with open(config.STATE_FILE) as f:
            return json.load(f)
    return {"created": now(), "cash": config.STARTING_BALANCE, "status": "alive",
            "api_cost_total": 0.0, "searches_total": 0, "cycles": 0,
            "positions": [], "closed": [], "analyses": [], "log": [],
            "profile": getattr(config, "PROFILE", "default")}


def save(s):
    tmp = config.STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, indent=1, ensure_ascii=False)
    os.replace(tmp, config.STATE_FILE)


def log(s, msg):
    line = f"{now()}  {msg}"
    print(line)
    s["log"] = (s["log"] + [line])[-300:]


def position_value(p):
    return p["shares"] * p.get("mark", p["entry_price"])


def equity(s):
    return s["cash"] + sum(position_value(p) for p in s["positions"])
