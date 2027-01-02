"""Reading and writing the JSON files. A file is replaced in one step, so a stopped run never leaves half of one."""
import json


def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:       # missing or damaged: start from nothing
        return default


def dump(p, o):
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    t.replace(p)
