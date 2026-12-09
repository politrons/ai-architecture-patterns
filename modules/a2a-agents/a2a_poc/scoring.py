from __future__ import annotations

import re
from typing import Any


TOKEN_RE = re.compile(r"[a-zA-Z0-9áéíóúñü]+")


def _normalize(text: str) -> str:
    return text.casefold()


def _tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(_normalize(text))


def score_text_for_skill(text: str, skill: dict[str, Any]) -> float:
    """We use multiple patterns to determine which agent is more accurate for the task.
    Like check if the text in the payload is part of the tags of the skill, or is in the example list of task.
    Finally, we check the name of the skill to see if is also part of the text"""
    lowered = _normalize(text)
    score = 0.0

    for tag in skill.get("tags", []):
        if _normalize(tag) in lowered:
            score += 2.0

    for example in skill.get("examples", []):
        for token in _tokens(example):
            if len(token) > 3 and token in lowered:
                score += 0.4

    skill_name = skill.get("name", "")
    if skill_name and _normalize(skill_name) in lowered:
        score += 2.0

    return score


def best_skill_for_card(text: str, card: dict[str, Any]) -> tuple[str | None, float]:
    """We get the Skills from agent and we calc a score for that card"""
    best_skill: str | None = None
    best_score = 0.0
    for skill in card.get("skills", []):
        score = score_text_for_skill(text, skill)
        if score > best_score:
            best_score = score
            best_skill = str(skill.get("name") or skill.get("id"))
    return best_skill, best_score


def score_text_for_card(text: str, card: dict[str, Any]) -> float:
    _, score = best_skill_for_card(text, card)
    return score

