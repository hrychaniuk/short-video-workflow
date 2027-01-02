"""Check object identity and surface coverage across time, independent of camera motion."""
from collections import Counter
import re


class NeedReference(ValueError):
    """Only the author can supply the missing side of a real, specific object."""


def demand_view(condition, item, message):
    if condition:
        return
    if item.get("basis") == "exact":
        raise NeedReference(message + ". Ask the author for a reference of this real object")
    if item.get("basis") == "original":
        message += ". Draw a designed master with the needed angles first"
    raise ValueError(message)


def demand(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and len(value.strip()) >= 3


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", value)


def surfaces(names):
    return isinstance(names, list) and bool(names) and all(identifier(s) for s in names)


def resolve_view(key, item, step, sid, inspect_file):
    name = step.get("view")
    tag = f"{sid}/{key}/{name}"
    views = item.get("views", {})
    demand_view(identifier(name) and isinstance(views, dict) and name in views, item,
                f"MISSING_VIEW {tag}: select an inspected master")
    parts = item.get("parts")
    demand(isinstance(parts, dict) and parts and
           all(identifier(k) and text(v) for k, v in parts.items()), f"NO_PARTS {tag}")
    view = views[name]
    demand_view(isinstance(view, dict) and text(view.get("path")) and text(view.get("region")), item,
                f"NO_MASTER {tag}: supply a file and the relevant area")
    required = step.get("surfaces")
    demand(surfaces(required), f"{tag}: list the required surfaces")
    demand_view(surfaces(view.get("surfaces")) and set(required) <= set(view["surfaces"]), item,
                f"UNCOVERED_SURFACE {tag}: need evidence of {required}")
    source = view.get("source")
    demand_view(item.get("basis") in ("exact", "original") and
                (source in ("observed", "verified-model", "verified-drawing") or
                 (source == "designed" and item["basis"] == "original")), item,
                f"UNKNOWN_GEOMETRY {tag}: verify the actual surface or change the shot")
    visible, hidden = view.get("visible"), view.get("hidden", {})
    demand(isinstance(visible, dict) and visible and all(text(v) for v in visible.values())
           and isinstance(hidden, dict) and all(text(v) for v in hidden.values())
           and not set(visible).intersection(hidden) and set(visible) | set(hidden) == set(parts),
           f"PART_COVERAGE {tag}: account for every visible or hidden part")
    demand(view.get("verdict") == "pass" and text(view.get("seen")),
           f"UNREVIEWED_MASTER {tag}: inspect this view against the same design")
    kind = view.get("kind")
    demand(kind in ("exterior", "cutaway", "detail", "interior"), f"Unknown view kind {tag}")
    files = [view["path"]]
    if kind == "cutaway":
        demand(text(view.get("evidence")) and text(view.get("section")),
               f"CUTAWAY {tag}: document section plane and source diagram")
        files.append(view["evidence"])
    details = view.get("details", {})
    demand(isinstance(details, dict) and set(details) <= set(visible),
           f"{tag}: details must belong to visible parts")
    files.extend(details.values())
    for path in dict.fromkeys(files):
        inspect_file(path)
    return dict(view=name, region=view["region"], files=list(dict.fromkeys(files)),
                description=item["description"], section=view.get("section"), visible=visible,
                canonical={k: parts[k] for k in visible}, hidden=hidden, surfaces=required)


def resolve(shots, cards, inspect_file, marked=False, waiting=None):
    """Masters of every shot. Marked: only a subject the author marked exact gets one.

    With waiting, a shot whose master is missing is recorded there and the other shots go on."""
    counts = Counter(key for shot in shots for key in set(shot["uses"]))
    result = {}
    for shot in shots:
        try:
            found = resolve_shot(shot, cards, counts, inspect_file, marked)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            if waiting is None:
                raise
            waiting[shot["id"]] = error
            continue
        if found:
            result[shot["id"]] = found
    return result


def resolve_shot(shot, cards, counts, inspect_file, marked):
    result = {}
    sid = shot["id"]
    subjects = {k for k in shot["uses"] if cards[k]["role"] == "subject"}
    requested = shot.get("views", {})
    demand(isinstance(requested, dict) and set(requested) == subjects,
           f"MISSING_VIEW {sid}: classify every subject in views")
    demand(subjects or text(shot.get("no_subject")), f"{sid}: inventory subjects or explain no_subject")
    for key, plan in requested.items():
        item = cards[key]
        tag = f"{sid}/{key}"
        if marked:
            demand(isinstance(plan, dict) and type(plan.get("exact", False)) is bool,
                   f"{tag}: exact is true only where the author asked for an exact object")
            if not plan.get("exact"):
                continue
        demand(isinstance(plan, dict) and plan.get("complexity") in ("simple", "complex"),
               f"CLASSIFY {tag}: assess structure before drawing")
        change = plan.get("change")
        demand(change in ("none", "turn", "articulate", "reveal", "viewpoint"),
               f"{tag}: specify how visibility changes")
        route = plan.get("route", [])
        if not marked and not route and plan["complexity"] == "simple" and change == "none":
            demand(counts[key] == 1 and text(plan.get("reason")) and "parts" not in item
                   and "views" not in item and item.get("basis") != "exact"
                   and shot["move"]["kind"] not in ("orbit", "reverse", "rise", "track"),
                   f"MASTER_REQUIRED {tag}: only a simple one-off with unchanged surfaces can skip")
            continue
        demand(isinstance(route, list) and route and all(isinstance(v, dict) for v in route),
               f"MISSING_VIEW {tag}: plan the surfaces before generating")
        if change == "none":
            demand(len(route) == 1 and shot["move"]["kind"] not in ("orbit", "reverse"),
                   f"{tag}: declare the visibility change")
        else:
            demand(len(route) >= 3,
                   f"INCOMPLETE_ROUTE {tag}: cover start, intermediate and end or split the shot")
        resolved = [resolve_view(key, item, step, sid, inspect_file) for step in route]
        if change != "none":
            regions = {(v["files"][0], v["region"]) for v in resolved}
            demand(len(regions) > 1, f"INCOMPLETE_ROUTE {tag}: same image region throughout")
        result[key] = resolved
    return result


def frame_inputs(shot, masters, slot):
    files, rules, questions, compare, routes = [], [], {}, {}, {}
    for key, route in masters.get(shot["id"], {}).items():
        item = route[-1] if slot.endswith("-end") else route[0]
        compare[key] = item["canonical"]
        routes[key] = [{k: v[k] for k in ("view", "region", "surfaces", "files")} for v in route]
        files.extend(item["files"])
        label = f"{key}/{item['view']}"
        rules.append(f"Match {label} in {item['files'][0]} ({item['region']}). {item['description']}")
        if item["section"]:
            rules.append("Section: " + item["section"])
        for part, requirement in item["visible"].items():
            rules.append(f"Visible {part}: {requirement}.")
            questions[f"{label}: does {part} match the master ({requirement})?"] = "critical"
        for part, reason in item["hidden"].items():
            rules.append(f"Keep {part} out of view ({reason}).")
    return {"attach": list(dict.fromkeys(files)), "identity": " ".join(rules), "checks": questions,
            "compare": compare, "routes": routes}
