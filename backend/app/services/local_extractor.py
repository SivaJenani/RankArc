"""Conservative, zero-cost MCQ extraction. Unknown answers stay unknown."""
import re
from collections import Counter
from typing import Any
from app.services.sections import section_heading, categories_from_questions
from app.services.page_furniture import clean_question_text, drop_running_lines

# A printed question start: an optional "Q.", then the number, then a dot, bracket or colon.
Q_START = re.compile(r"(?m)^[ \t]*(?:(?:Q(?:uestion)?[ \t]*\.?[ \t]*)(\d{1,4})(?:[ \t]*[.)、:]|[ \t]+(?=\S))|(\d{1,4})[ \t]*[.)、:])[ \t]*(?=\S|$)", re.I)
# The same start, but the number has to sit at the left margin.
MARGIN_START = re.compile(r"^[ \t]{0,3}(?:(?:Q(?:uestion)?[ \t]*\.?[ \t]*)(\d{1,4})(?:[ \t]*[.)、:]|[ \t]+)|(\d{1,4})[ \t]*[.)、:])[ \t]*(?=\S|$)", re.I)
WORD = re.compile(r"[A-Za-z]{3,}")
OPTION = re.compile(r"(?<!\S)(?:\(([A-Ea-e1-5])\)|([A-Ea-e])[.)\]:])[ \t]*")
# A bracketed label can sit hard against a diagram line, as in "|_|(1)8W", where the
# pattern above does not see it because the character before it is not a space.
OPTION_LOOSE = re.compile(r"(?<!\w)(?:\(([A-Ea-e1-5])\)|([A-Ea-e])[.)\]:])[ \t]*")
ANSWER = re.compile(r"\b(?:Ans(?:wer)?(?:\s+key)?|Correct\s+(?:answer|option))\s*[:.\-]?\s*(?:Option\s*)?\(?([A-Ea-e1-5])\)?\b", re.I)
KEY_HEADING = re.compile(r"(?im)^\s*(?:answer\s+key|answers|solutions)\s*:?[ \t]*$")
SET_HEADING = re.compile(r"(?im)^\s*(?:(?:paper|set|shift)\s+(?:[A-Z]|\d+)(?:[^\n]{0,70})|[^\n]{0,70}\bHELD\s+ON\s*:[^\n]+)\s*$")


def label(value):
    return chr(64 + int(value)) if value.isdigit() else value.upper()


def _labels(matches):
    return [label(match.group(1) or match.group(2)) for match in matches]


def _complete(matches):
    """True when the matches read as an A, B, C ... run of at least two labels."""
    return len(matches) >= 2 and _labels(matches) == list("ABCDE"[:len(matches)])


def _unit_filtered(body, matches):
    """Drop a bare label that only follows a number, as in "a current of 2 A."."""
    return [match for match in matches
            if ")" in match.group() or not re.search(r"\d\s+$", body[:match.start()])]


def _pick_matches(body):
    """Choose the label run for one question, never worse than the plain pattern.

    The loose pattern and the unit rule are preferred, because they keep a unit at the end
    of a stem and find a label printed against a diagram line. Each is only used when it
    leaves a complete run; otherwise the next one is tried, so a question is never dropped
    for the sake of the rule.
    """
    strict = list(OPTION.finditer(body))
    loose = list(OPTION_LOOSE.finditer(body))
    for matches in (loose, strict):
        for candidate in (_unit_filtered(body, matches), matches):
            if _complete(candidate):
                return candidate
    return None


def parse_block(number: int, body: str) -> dict | None:
    answer_match = ANSWER.search(body)
    correct = label(answer_match.group(1)) if answer_match else None
    explanation_match = re.search(r"\b(?:Explanation|Solution)\s*:\s*(.*)", body, re.I | re.S)
    explanation = explanation_match.group(1).strip() if explanation_match else None
    end = min([m.start() for m in (answer_match, explanation_match) if m] or [len(body)])
    body = body[:end].strip()
    matches = _pick_matches(body)
    if not matches:
        return None
    # Lowercase row labels inside paired lists belong to the stem.
    if re.search(r"\(a\).*?\b1[.)]\s+.*?\(b\).*?\b2[.)]\s+", body, re.S):
        for index, marker in enumerate(matches):
            if marker.group().strip() in {"(A)", "A.", "A)"}:
                matches = matches[index:]
                break
    # Require an A,B,... or (1),(2),... sequence. Reject ambiguous repeated labels.
    if not _complete(matches):
        return None
    stem = body[:matches[0].start()].strip()
    if not stem:
        return None
    options = []
    for i, match in enumerate(matches):
        text = body[match.end():matches[i + 1].start() if i + 1 < len(matches) else len(body)].strip()
        if not text:
            return None
        lbl = label(match.group(1) or match.group(2))
        options.append({"label": lbl, "option_text": text, "is_correct": lbl == correct})
    if correct and correct not in [o["label"] for o in options]:
        return None
    return {"question_number": number, "question_text": clean_question_text(stem), "question_type": "mcq",
            "explanation": explanation, "options": options}


def _question_starts(body: str, headings) -> tuple[list, bool]:
    """Pick the printed question starts, and say whether the numbering made sense.

    A start counts only when its number sits at the left margin, the rest of that line
    carries a real word, and the number roughly follows the previous one. A jump is
    believable only when a set heading sits between the two, or when numbering restarts
    at 1. A wrapped formula line such as "4.003 u, respectively" is therefore not a start.
    """
    candidates = list(Q_START.finditer(body))
    starts = []
    rejected = []
    previous = None
    previous_end = 0
    for match in candidates:
        line_start = body.rfind("\n", 0, match.start()) + 1
        line_end = body.find("\n", match.start())
        line = body[line_start: line_end if line_end >= 0 else len(body)]
        margin = MARGIN_START.match(line)
        if not margin or not WORD.search(line[margin.end():]):
            rejected.append(match.start())
            continue
        number = int(margin.group(1) or margin.group(2))
        if not 1 <= number <= 1000:
            continue
        if previous is not None and not 1 <= number - previous <= 3:
            heading_between = any(previous_end <= heading.start() < match.start() for heading in headings)
            if not heading_between and number != 1:
                rejected.append(match.start())
                continue
        starts.append(match)
        previous = number
        previous_end = match.end()
    reliable = not candidates or len(starts) >= len(candidates) * 0.7
    return starts, rejected, reliable


def extract_questions(raw_text: str, tolerant: bool = False) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw_text = raw_text.replace("\r\n", "\n").replace("\xa0", " ")
    # The running head and foot belong to the page, never to a question or a choice.
    raw_text = drop_running_lines(raw_text)
    key_match = KEY_HEADING.search(raw_text)
    key = {}
    body = raw_text
    if key_match:
        body = raw_text[:key_match.start()]
        key_text = raw_text[key_match.end():]
        for m in re.finditer(r"\b(\d{1,4})\s*[.):\-]?\s*\(?([A-Ea-e])\)?(?=\s|[,;]|$)", key_text):
            num, val = int(m.group(1)), m.group(2).upper()
            if num in key and key[num] != val:
                raise ValueError("The answer key contains conflicting answers. Please check it.")
            key[num] = val
    headings = list(SET_HEADING.finditer(body))
    starts, rejected_starts, starts_reliable = _question_starts(body, headings)
    sections = [match for match in re.finditer(r"(?m)^.+$", body) if section_heading(match.group())]
    questions = []
    warnings = []
    skipped = []
    group_counts = Counter()
    seen = set()
    implicit = 1
    last_num = None
    last_explicit = None
    for i, start in enumerate(starts):
        number = int(start.group(1) or start.group(2))
        if number < 1:
            continue
        end = starts[i + 1].start() if i + 1 < len(starts) else len(body)
        chunk = body[start.end():end]
        # Do not attach the next shift or section heading to the last option.
        next_heads = [m.start() for m in headings + sections if start.end() <= m.start() < end]
        if next_heads:
            chunk = body[start.end():min(next_heads)]
        question = parse_block(number, chunk)
        if question is None:
            # A number that only looked like a start can cut a real question in half.
            # End the question there instead of losing it altogether.
            for cut in [offset for offset in rejected_starts if start.end() <= offset < end]:
                question = parse_block(number, body[start.end():cut])
                if question:
                    break
            if question is None:
                skipped.append(number)
                continue
        preceding = [m for m in headings if m.start() < start.start()]
        explicit = " ".join(preceding[-1].group().split()) if preceding else None
        if explicit != last_explicit:
            implicit = 1
            last_num = None
        if last_num is not None and number <= last_num:
            # Numbering restarted under the same heading (several shifts in one file):
            # keep every question in a separate part instead of rejecting the file.
            implicit += 1
        group = explicit or f"Paper {implicit}"
        if explicit and implicit > 1:
            group = f"{explicit} (part {implicit})"
        if (group, number) in seen:
            raise ValueError(f"Duplicate question {number} in {group}. Please check numbering.")
        seen.add((group, number))
        last_num, last_explicit = number, explicit
        question["paper_set"] = group
        preceding_section = [match for match in sections if match.start() < start.start()
                             and (not preceding or match.start() > preceding[-1].start())]
        question["section"] = section_heading(preceding_section[-1].group()) if preceding_section else None
        # A single trailing key is ambiguous across multiple sets. Never reuse it silently.
        if key and not ANSWER.search(chunk):
            if number in key:
                for option in question["options"]:
                    option["is_correct"] = option["label"] == key[number]
                if not any(o["is_correct"] for o in question["options"]):
                    raise ValueError(f"The answer key references a missing option for question {number}.")
        questions.append(question)
        group_counts[group] += 1
    if key and len(group_counts) > 1:
        raise ValueError("A shared answer key is ambiguous across multiple sets. Upload one set with its key at a time.")
    if not questions:
        raise ValueError("No complete multiple-choice questions found. Use numbered questions with options A-D (or (1)-(4)).")
    if skipped and tolerant:
        warnings.append(f"Could not read question(s) {', '.join(map(str, skipped[:20]))} automatically. "
                        "They are missing from this paper. Re-upload a clearer copy or add them in Review.")
    elif skipped:
        # Partial success must never quietly become a shorter, apparently complete exam.
        raise ValueError(f"Could not safely split question(s) {', '.join(map(str, skipped[:12]))}. Check their numbering/options or upload a clearer file.")
    unknown = sum(not any(o["is_correct"] for o in q["options"]) for q in questions)
    if unknown:
        warnings.append(f"{unknown} question(s) have no answer key. Mark their correct answers in Review before starting a scored test.")
    warnings.append("Check extracted questions and options against the source before starting. Diagrams and complex layouts may need manual review.")
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    title = lines[0] if lines and not Q_START.match(lines[0]) else "Uploaded paper"
    dur = re.search(r"\b(?:duration|time)\s*:?\s*(\d+)\s*(hours?|hrs?|minutes?|mins?)\b", body[:8000], re.I)
    duration = int(dur.group(1)) * (60 if dur.group(2).lower().startswith(("h",)) else 1) if dur else None
    meta = {"exam_title": title, "paper_sets": [{"label": k, "q_count": v} for k, v in group_counts.items()],
            "categories": categories_from_questions(questions),
            "duration_minutes": duration, "warnings": warnings,
            "question_starts_reliable": starts_reliable,
            "extraction_method": "local-text-or-tesseract", "unkeyed_questions": unknown}
    return meta, questions
