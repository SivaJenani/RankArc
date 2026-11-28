"""Read printed section headings and associate their actual question ranges."""
import re

KNOWN_HEADING = re.compile(
    r"(?:general (?:awareness|knowledge|studies|science|english|questions)|"
    r"general intelligence(?:\s*(?:&|and)\s*reasoning)?|"
    r"(?:quantitative|numerical|mental) (?:aptitude|ability)|"
    r"aptitude(?:\s*(?:&|and)\s*(?:mental ability|reasoning))?|"
    r"(?:logical|analytical|verbal|non-verbal) reasoning|reasoning|"
    r"english (?:comprehension|language)|tamil (?:eligibility|language)|"
    r"mathematics|general tamil|பொது அறிவு|பொதுத்தமிழ்)", re.I
)


def section_heading(text):
    text = " ".join(text.split()).strip()
    text = re.sub(r"\s+Q(?:uestions?)?\.?\s*\d+\s*[-–—]\s*\d+\s*$", "", text, flags=re.I)
    if KNOWN_HEADING.fullmatch(text):
        return text
    explicit = re.fullmatch(r"(?:section|part)\s+([A-Z]|[IVX]+|\d+)(?:\s*[:.\-–—]\s*(.{2,90}))?", text, re.I)
    if explicit:
        return explicit[2] or text
    return None


def categories_from_questions(questions):
    if not any(question.get("section") for question in questions):
        return []
    categories = []
    for question in questions:
        name = question.get("section") or "Unspecified section"
        paper_set = question.get("paper_set")
        number = question["question_number"]
        if categories and categories[-1]["name"] == name and categories[-1].get("paper_set") == paper_set and number > categories[-1]["q_end"]:
            categories[-1]["q_end"] = number
            categories[-1]["count"] += 1
        else:
            categories.append({"name": name, "q_start": number, "q_end": number,
                               "count": 1, "paper_set": paper_set})
    return categories


def question_section(categories, number, paper_set=None):
    matches = [category["name"] for category in categories
               if isinstance(category.get("q_start"), int) and isinstance(category.get("q_end"), int)
               and category["q_start"] <= number <= category["q_end"]
               and (not category.get("paper_set") or category["paper_set"] == paper_set)]
    return matches[0] if len(matches) == 1 else None


def page_section_markers(words):
    """Group nearby OCR/native words into heading lines using their coordinates."""
    rows = []
    for word in sorted(words, key=lambda item: item[2] + item[4] / 2):
        center = word[2] + word[4] / 2
        if not rows or center - rows[-1][0] > max(3, word[4] * .45):
            rows.append((center, []))
        rows[-1][1].append(word)
    markers = []
    for center, row in rows:
        name = section_heading(" ".join(word[0] for word in sorted(row, key=lambda item: item[1])))
        if name:
            markers.append((center, name))
    return markers
