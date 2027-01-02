"""Local accounting for snapshots supplied by the host. No network or transcript access."""
from datetime import datetime, timezone
import json
import re
import settings

# The author's reserve. At this much or less left in a window of a day or shorter the agent warns and asks.
# The reserve is the author's to waive: their word to continue lifts the stop until those limits reset.
RESERVE = 20
DAY = 1440
WAIVER = "limit-waived.json"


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


def readings(folder):
    path = folder / "limit.json"
    return json.loads(path.read_text(encoding="utf8")) if path.is_file() else {}


def low(folder, now=None):
    """Say what is left, from the last reading alone. A passed reset clears it."""
    now = now or datetime.now(timezone.utc).timestamp()
    for mins, row in readings(folder).items():
        left = 100 - row["used"]
        if int(mins) <= DAY and left <= RESERVE and (row["reset"] is None or row["reset"] > now):
            when = (datetime.fromtimestamp(row["reset"]).astimezone().strftime("%H:%M %d.%m")
                    if row["reset"] else "невідомо")
            return f"Лишилося {left:g}% ліміту на {int(mins)/60:g} год. Поріг {RESERVE}%. Оновлення: {when}"
    return None


def waived(folder, now=None):
    """The author's word to work past the reserve, while it holds."""
    path = folder / WAIVER
    if not path.is_file():
        return None
    record = json.loads(path.read_text(encoding="utf8"))
    now = now or datetime.now(timezone.utc).timestamp()
    return record if record["until"] > now else None


def exhausted(folder, now=None):
    """Explain why the agent stops and asks. The author's word to continue lifts it."""
    return None if waived(folder, now) else low(folder, now)


def note(folder, now=None):
    """The warning that stays on screen while the author lets the work run past the reserve."""
    text = low(folder, now)
    return text + ". Автор дозволив працювати далі" if text and waived(folder, now) else None


def waive(folder, words, now=None):
    """Record the author's own words. They hold until the limits of a day or shorter reset, a day at most."""
    if not isinstance(words, str) or not words.strip():
        raise ValueError("Record the author's exact words")
    now = now or datetime.now(timezone.utc).timestamp()
    resets = [row["reset"] for mins, row in readings(folder).items() if int(mins) <= DAY]
    day = now + DAY * 60
    until = min(max(resets), day) if resets and all(r and r > now for r in resets) else day
    write(folder / WAIVER, dict(words=words.strip(), at=datetime.fromtimestamp(now, timezone.utc).isoformat(),
                                until=until))
    return "The reserve is lifted until " + datetime.fromtimestamp(until, timezone.utc).isoformat()


def remember(folder, raw):
    """Keep only percentages and reset times. An empty reading never clears a stop."""
    found = windows(raw)
    if found:
        write(folder / "limit.json", found)


def write(path, data):
    tmp = path.with_suffix(".tmp")
    if path.is_symlink() or tmp.is_symlink():
        raise ValueError("Expected a local usage file")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)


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


def track(folder, phase, key, raw, tokens=None, outcome="ok", repair_of=None):
    path = folder / "usage.json"
    if path.is_symlink():
        raise ValueError("Expected local usage file")
    events = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    if repair_of is not None and phase != "before":
        raise ValueError("Specify the repair target only before a generation")
    if phase == "summary":
        done = [e for e in events.values() if "after" in e]
        known = [e["tokens"] for e in done if e["tokens"] is not None]
        summary = f"{len(done)} finished, {len(events)-len(done)} pending"
        if known:
            summary += f", {sum(known)} measured tokens across {len(known)}/{len(done)} attempts"
        else:
            summary += ", tokens unavailable"
        return "\n".join([summary, *(report(e) for e in done)])
    if phase == "check":
        remember(folder, raw)
        if note(folder):
            return "OK. " + note(folder)
        return exhausted(folder) or ("OK" if windows(raw) else "Limits unavailable")
    if not key or not re.fullmatch(r"[a-z0-9_-]{1,80}", key):
        raise ValueError("Supply a unique attempt ID")
    if tokens is not None and (type(tokens) is not int or tokens < 0 or phase != "after"):
        raise ValueError("Only report non-negative generation token counts after a call")
    now = datetime.now(timezone.utc).isoformat()
    if phase == "before":
        if key in events:
            raise ValueError("Attempt already recorded. Give each retry a new ID.")
        remember(folder, raw)
        stop = exhausted(folder)
        if stop:
            raise ValueError("Generation stopped. " + stop + ". Ask the author whether to wait for the reset or "
                             "to continue. Their word to continue is recorded with usage ID continue --words")
        events[key] = dict(id=key, started=now, before=windows(raw))
        message = "Baseline stored"
        if repair_of is not None:
            if not re.fullmatch(r"[a-z0-9_-]{1,80}", repair_of) or repair_of == key:
                raise ValueError("Supply the original attempt ID as the repair target")
            if events.get(repair_of, {}).get("repair_of"):
                raise ValueError("Use the original attempt ID across all automatic corrections")
            repairs = [e for e in events.values() if e.get("repair_of") == repair_of]
            if any("after" not in e for e in repairs):
                raise ValueError("Finish the pending correction before starting another")
            limit = settings.episode(folder)["config"]["corrections"]["max_per_item"]
            if len(repairs) >= limit:
                raise ValueError("Repair limit reached. Stop generation and propose an alternative.")
            events[key]["repair_of"] = repair_of
            message = f"Correction {len(repairs) + 1}/{limit} for {repair_of}"
    elif phase == "after" and key in events and "after" not in events[key]:
        events[key].update(finished=now, after=windows(raw), tokens=tokens, outcome=outcome)
        remember(folder, raw)
        message = report(events[key])
    else:
        raise ValueError("No pending attempt for this ID")
    write(path, events)
    return message
