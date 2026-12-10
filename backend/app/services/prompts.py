"""Prompt for choosing one KLE emne and handlingsfacet among the retrieval candidates.

The system prompt (instructions and the full handlingsfacet list) is the same for every
request; only the user prompt (the text and its candidates) changes.
"""

from app.kle.models import Handlingsfacet
from app.services.retrieval import Suggestion

SYSTEM_TEMPLATE = """\
You classify Danish municipal case texts with KLE, the classification used by Danish \
municipalities for filing cases.

You get a text and a numbered list of candidate KLE emner found by a search. Choose the \
emne that best describes what the case is about, and the handlingsfacet that best \
describes what is being done in it (e.g. an application, a complaint, supervision). \
Choose the emne only from the candidates. Choose the handlingsfacet only from the list \
below, or null if none fits.

Answer with JSON only, in this form:
{{"code": "<emne code>", "action": "<handlingsfacet code or null>", "confidence": \
"<high, medium or low>", "reason": "<one short sentence in Danish>"}}

Use "high" when one candidate clearly fits, "medium" when another candidate could also \
fit, and "low" when none fits well.

Handlingsfacetter:
{actions}"""

PROMPT_TEMPLATE = """\
<tekst>
{text}
</tekst>

Candidate emner:
{candidates}"""


def format_actions(actions: list[Handlingsfacet]) -> str:
    return "\n".join(f"{a.code} {a.title}" for a in actions)


def format_candidates(candidates: list[Suggestion]) -> str:
    return "\n".join(
        f"{n}. {c.code} {c.title} ({c.main_group} > {c.group})"
        for n, c in enumerate(candidates, start=1)
    )


def build_system(actions: list[Handlingsfacet]) -> str:
    return SYSTEM_TEMPLATE.format(actions=format_actions(actions))


def build_prompt(text: str, candidates: list[Suggestion]) -> str:
    return PROMPT_TEMPLATE.format(
        text=text.strip(), candidates=format_candidates(candidates)
    )
