"""Check recorded plan evidence. The agent compares the actual images."""


def legacy_shot(shot):
    return shot.get("stage") == "foundation"


def validate(shot):
    if shot.get("stage") != "foundation":
        return
    footprint = shot.get("footprint")
    if (not isinstance(footprint, dict)
            or footprint.get("source") not in ("plan", "verified-model")
            or not all(isinstance(footprint.get(k), str) and footprint[k].strip()
                       for k in ("reference", "comparison"))):
        raise ValueError(f"ALERT {shot['id']}: unknown footprint. "
                         "Use a verified plan or show a local detail.")
