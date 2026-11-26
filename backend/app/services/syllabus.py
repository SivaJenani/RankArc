"""Conservative, local keyword hints from the user's syllabus."""
import re

STOP_WORDS = set("the and for with from this that which what when where into are was were have has will shall paper examination syllabus marks questions general study studies unit topic topics".split())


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
