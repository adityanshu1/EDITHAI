"""Wake phrase: match "Hey EDITH" at the start of what Whisper heard."""
import re

# Whisper often spells the name differently, so accept close forms.
PHRASE = re.compile(
    r"^\W*(?:hey|hi|ok|okay)[\s,.]+(?:edith|edit|eddie|edie|idith|adith)\b[\s,.!?:-]*(.*)$",
    re.I | re.S)


def parse(text: str) -> str | None:
    """Return the command after the wake phrase ('' if alone), else None."""
    match = PHRASE.match(text)
    return match.group(1).strip() if match else None
