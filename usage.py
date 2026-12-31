"""Local accounting for snapshots supplied by the host. No network or transcript access."""
from datetime import datetime, timezone
import json
import re


def windows(raw):
    buckets = raw.get("rateLimitsByLimitId") or {}
    bucket = buckets.get("codex") or raw.get("rateLimits") or {}
    if bucket.get("limitId") not in (None, "codex"):
        return {}
    result = {}
    for name in ("primary", "secondary"):
        row = bucket.get(name) or {}
        mins, used, reset = (row.get(k) for k in ("windowDurationMins", "usedPercent", "resetsAt"))
        if type(mins) is not int or mins <= 0:
            continue
        if type(used) not in (int, float) or not 0 <= used <= 100:
            continue
        result[str(mins)] = {"used": used, "reset": reset if type(reset) is int and reset > 0 else None}
    return result


def report(record):
    parts = [record["id"], record["outcome"]]
    for mins, current in record["after"].items():
        old = record["before"].get(mins)
        used, reset = current["used"], current["reset"]
        delta = "change unavailable"
        if old and reset and old["reset"] == reset and used >= old["used"]:
            diff = used - old["used"]
            delta = f"+{diff:g} pp" if diff else "no visible change"
        label = {"300": "5h", "1440": "24h", "10080": "7d"}.get(mins, mins + " min")
        when = datetime.fromtimestamp(reset, timezone.utc).isoformat() if reset else "unknown"
        parts.append(f"Codex account {label} {delta}, {used:g}% used, {100-used:g}% left, reset {when}")
    if not record["after"]:
        parts.append("account limits unavailable")
    tokens = record["tokens"]
    parts.append(f"tokens {tokens}" if tokens is not None else "tokens unavailable")
    return " | ".join(parts)


def track(folder, phase, key, raw, tokens=None, outcome="ok"):
    path = folder / "usage.json"
    if path.is_symlink():
        raise ValueError("Expected local usage file")
    events = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    if phase == "summary":
        done = [e for e in events.values() if "after" in e]
        known = [e["tokens"] for e in done if e["tokens"] is not None]
        summary = f"{len(done)} finished, {len(events)-len(done)} pending"
        if known:
            summary += f", {sum(known)} measured tokens across {len(known)}/{len(done)} attempts"
        else:
            summary += ", tokens unavailable"
        return "\n".join([summary, *(report(e) for e in done)])
    if not key or not re.fullmatch(r"[a-z0-9_-]{1,80}", key):
        raise ValueError("Supply a unique attempt ID")
    if tokens is not None and (type(tokens) is not int or tokens < 0 or phase != "after"):
        raise ValueError("Only report non-negative generation token counts after a call")
    now = datetime.now(timezone.utc).isoformat()
    if phase == "before":
        if key in events:
            raise ValueError("Attempt already recorded. Give each retry a new ID.")
        events[key] = dict(id=key, started=now, before=windows(raw))
        message = "Baseline stored"
    elif phase == "after" and key in events and "after" not in events[key]:
        events[key].update(finished=now, after=windows(raw), tokens=tokens, outcome=outcome)
        message = report(events[key])
    else:
        raise ValueError("No pending attempt for this ID")
    tmp = path.with_suffix(".tmp")
    if tmp.is_symlink():
        raise ValueError("Expected local temporary file")
    tmp.write_text(json.dumps(events, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)
    return message
