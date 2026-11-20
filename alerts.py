"""Messages for the owner, posted to the report issue by the workflow (instant phone notification).
Agents append; scripts/post.sh posts and clears."""
import json
import os
from datetime import datetime, timezone

PATH = os.path.join("state", "cache", "alerts.json")


def add(profile, text):
    items = pop_all(clear=False)
    items.append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "agent": profile, "text": text})
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, "w") as f:
        json.dump(items[-50:], f, ensure_ascii=False)


def pop_all(clear=True):
    if not os.path.exists(PATH):
        return []
    with open(PATH) as f:
        items = json.load(f)
    if clear:
        os.remove(PATH)
    return items


if __name__ == "__main__":  # prints a Markdown comment and clears, or prints nothing
    items = pop_all()
    if items:
        print("## تنبيه فوري")
        for x in items:
            print(f"- `{x['agent']}` {x['at'][:16].replace('T', ' ')} UTC — {x['text']}")
        print("\nأموال افتراضية فقط.")
