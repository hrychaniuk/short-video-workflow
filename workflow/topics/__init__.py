"""Register trusted topic modules here. Episode data only selects a name."""
from . import architecture

MODULES = {"architecture": architecture}
CHOICES = ("general", *MODULES)


def resolve(state, shot=None):
    shot = {} if shot is None else shot
    if "topic" not in shot and "topic" not in state:
        # Episodes made before topic selection used a dedicated stage marker.
        if architecture.legacy_shot(shot):
            return "architecture"
    topic = shot.get("topic", state.get("topic", "general"))
    if topic not in CHOICES:
        raise ValueError(f"Unknown topic {topic!r}. Choose from {', '.join(CHOICES)}.")
    return topic


def validate(shot, state):
    topic = resolve(state, shot)
    if topic in MODULES:
        MODULES[topic].validate(shot)
