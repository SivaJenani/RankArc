"""Conservative, local keyword hints from the user's syllabus."""
import re

STOP_WORDS = set("the and for with from this that which what when where into are was were have has will shall paper examination syllabus marks questions general study studies unit topic topics".split())


def syllabus_error(text: str) -> str | None:
    """Check document content, not its filename. This does not certify provenance."""
    options = len(re.findall(r"(?:\([A-Da-d]\)|(?m:^[ \t]*[A-Da-d][.)]))\s*\S", text))
    answers = len(re.findall(r"\b(?:correct\s+)?ans(?:wer)?\s*[:.\-]\s*[A-D]\b", text, re.I))
    question_title = re.search(r"(?im)^\s*(?:[\w -]{0,60})\b(?:question paper|answer key|model paper|practice test)\b", text[:3000])
    syllabus_heading = re.search(r"\bsyllab(?:us|i)\b|பாடத்திட்டம்|पाठ्यक्रम", text, re.I)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    outline_lines = [line for line in lines if re.match(
        r"^(?:[•●▪*\-–]|\d+[.)]|\([a-zA-Z]\)|[a-zA-Z][.)])\s+", line)]
    question_prompts = len(re.findall(
        r"\b(?:choose|select|find|calculate|solve|determine|what|which|who|when)\b[^\n]{0,180}[?.:]|\?",
        text, re.I))
    # Pasted topic outlines often omit the document title. Require meaningful
    # structure instead of forcing users to add the literal word 'syllabus'.
    topic_outline = (len(text.strip()) >= 40 and len(lines) >= 3 and len(outline_lines) >= 2
                     and sum(len(terms(line)) >= 2 for line in outline_lines) >= 2
                     and question_prompts < 2)
    if options >= 8 or answers >= 3 or (question_title and not syllabus_heading):
        return "This document appears to be a question paper or answer key, but you uploaded it as a syllabus. Please upload the official exam syllabus in Profile settings."
    if not syllabus_heading and not topic_outline:
        return "We could not identify syllabus topics in this content. Include subject names and a list of their topics, or upload the official syllabus document."
    topic_lines = [line for line in text.splitlines() if len(terms(line)) >= 2
                   and not re.search(r"\bsyllabus\b|பாடத்திட்டம்|पाठ्यक्रम", line, re.I)]
    if not topic_lines:
        return "The document has no readable syllabus topic details. Please upload the complete official exam syllabus."
    return None


def terms(text: str) -> set[str]:
    return {word for word in re.findall(r"[^\W\d_]+", text.casefold())
            if len(word) > 2 and word not in STOP_WORDS}


def evaluate_syllabus(syllabus: str, questions: list[dict]) -> dict:
    topics = list(dict.fromkeys(line.strip() for line in syllabus.splitlines()
                               if 4 <= len(line.strip()) <= 240 and len(terms(line)) >= 2))
    topic_terms = [(topic, terms(topic)) for topic in topics]
    matched = {}
    for question in questions:
        words = terms(question.get("question_text", ""))
        for topic, keywords in topic_terms:
            if len(words & keywords) >= 2:
                matched[topic] = matched.get(topic, 0) + 1
    return {"matched_topics": [{"topic": topic, "question_count": count}
                               for topic, count in sorted(matched.items(), key=lambda item: -item[1])[:20]],
            "questions_checked": len(questions)}
