"""Read reviewed sections of pinned documents. Never load remote instructions."""
from hashlib import sha256

DRAWING = "Gridline/skills/drawing-qa/SKILL.md"
VIEWS = "Gridline/skills/visualization-rendering/SKILL.md"
PROMPT = "architect/skills/render-prompt/SKILL.md"
CRITIQUE = "construction-agent-skills/skills/render-critique-before-client/SKILL.md"

BY_STEP = {
    "facts": (DRAWING, VIEWS),
    "concepts": (VIEWS,),
    "board": (DRAWING, VIEWS, PROMPT),
    "images": (VIEWS, PROMPT, CRITIQUE),
    "video": (VIEWS, CRITIQUE),
    "fix": (DRAWING, VIEWS, PROMPT, CRITIQUE),
}

# Keep authoring, provider selection and optional tools under project control.
PASSAGES = {
    DRAWING: [("# Drawing QA", "## On-demand evidence")],
    VIEWS: [("## Preflight", "If a live CAD")],
    PROMPT: [
        ("3. **Structure the prompt**", "4. **Output the prompt**"),
        ("### Holding the same building", "### Negative prompts"),
    ],
    CRITIQUE: [("## Instructions", "## Follow-ups"), ("## Guardrails", "\n---")],
}


def excerpts(directory, step):
    vendor = directory / "vendor"
    checksums = {}
    for line in (vendor / "SHA256SUMS").read_text(encoding="utf8").splitlines():
        digest, name = line.split("  ", 1)
        checksums[name] = digest
    for name in BY_STEP[step]:
        data = (vendor / name).read_bytes()
        if sha256(data).hexdigest() != checksums.get(name):
            raise ValueError(f"Unverified local skill: {name}")
        text = data.decode("utf8")
        sections = []
        for start, stop in PASSAGES[name]:
            left = text.index(start)
            right = text.index(stop, left)
            sections.append(text[left:right].strip())
        yield f"--- Required architecture reading: {vendor / name} ---\n" + "\n\n".join(sections)
