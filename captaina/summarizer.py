import re
from datetime import datetime
from pathlib import Path
from captaina.llm import LLMClient

PROJECT_ROOT = Path(__file__).parent.parent
HISTORY_DIR = PROJECT_ROOT / "memory" / "history"

_SUMMARIZE_PROMPT = """\
Based on the following conversation, generate a structured session memory document and provide a topic of no more than 10 words for the filename.

Requirements:
- Total length 200~400 words, must not exceed 400 words
- Only record information that actually appeared in the conversation; omit sections with no content
- Do not fabricate or infer content not mentioned

Output strictly in the following format with no extra content:

Topic: <topic>

## Task Summary
<What was accomplished this session, 2~3 sentences>

## Technical Decisions
- <Confirmed technology choices, architectural decisions, key parameters>
- <Abandoned approaches and reasons (if any)>

## Key Findings
- <Important discoveries, paths, data, file locations, etc.>

## Constraints
- <Tools/methods/paths confirmed not to use this session and why>

## Next Steps
- <Incomplete tasks or next action items>

Conversation:
{convo}
"""


def _build_convo(history: list[dict], max_chars: int = 4000) -> str:
    messages = [m for m in history if m["role"] in ("user", "assistant")]
    lines = []
    total = 0
    for m in messages:
        role = "User" if m["role"] == "user" else "CaptainA"
        content = m["content"].strip()
        line = f"{role}: {content}"
        if total + len(line) > max_chars:
            remaining = max_chars - total
            if remaining > 50:
                lines.append(line[:remaining] + "…")
            break
        lines.append(line)
        total += len(line)
    return "\n".join(lines)


def save_summary(history: list[dict]) -> None:
    convo = _build_convo(history)
    if not convo:
        return

    try:
        llm = LLMClient()
        response = llm.chat([
            {"role": "system", "content": "You are a meticulous session memory assistant. Output only the required format, with no additional explanation."},
            {"role": "user", "content": _SUMMARIZE_PROMPT.format(convo=convo)},
        ])
    except Exception:
        return

    topic_m = re.search(r'Topic[：:]\s*(.+)', response)
    body_m = re.search(r'Topic[：:].+\n+([\s\S]+)', response)

    topic = topic_m.group(1).strip() if topic_m else "conversation"
    body = body_m.group(1).strip() if body_m else response.strip()

    topic = re.sub(r'[\\/:*?"<>|\n\r]', '_', topic)[:20]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    filename = f"{timestamp}_{topic}.txt"

    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    (HISTORY_DIR / filename).write_text(body, encoding="utf-8")
