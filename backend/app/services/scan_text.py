"""Read choices in page order, using aligned labels to recover inked-over markers."""
import re
from statistics import median

from app.services.matching import matching_stem

LABEL = re.compile(r"[^\w]*\(?([A-E])(?:\)|\.)[._:,-]*")
KEY = re.compile(r"\b(?:correct\s+(?:answer|ans)|answer|ans)\s*[:.=-]\s*\(?([A-E])\)?\b", re.I)
VISUAL = re.compile(
    r"\b(?:diagram|graph|chart|illustration|pictured|column [AB]|"
    r"(?:following|given|above|below|the) (?:image|picture|table)|"
    r"(?:image|picture|table) (?:above|below)|figure)\b(?![.\s]+of\s+speech)", re.I
)


def needs_visual(stem):
    # Matching exercises print two lists side by side, even without table rules.
    return VISUAL.search(stem) or (
        re.search(r"\bmatch\b", stem, re.I) and "(a)" in stem and "1." in stem and "2." in stem
    )


def underlined_terms(words, image):
    terms = []
    for text, x, y, width, height, _ in words:
        if width < height or not any(c.isalpha() for c in text):
            continue
        band = image.crop((x, y+int(height*.85), x+width, y+height+6)).convert("L")
        if any(sum(v < 145 for v in band.crop((0,j,width,j+1)).getdata()) > width*.94
               for j in range(band.height)):
            terms.append(text.strip(".,:;"))
    return " ".join(terms)


def center(word):
    return word[2] + word[4] / 2


def clean_words(words):
    if not words:
        return []
    height = median(w[4] for w in words if w[4] > 0)
    return [w for w in words if (w[4] >= height * .54 and w[3] >= height * .12)
            or re.fullmatch(r"[\d⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉+−×÷±=≠≤≥<>√∛∑∏∫∞∂∆ΔπθλμσΩαβγδ°%‰′″→←↔⇒⇔∈∉⊂⊆∪∩∅.,:;/()\[\]{}^_|]+", w[0])
            or w[3] > height * 3 and re.fullmatch(r"[-_—–]+", w[0])]


def phrase(words):
    from app.services.math_text import join_math_words
    text = join_math_words(w[0] for w in words)
    text = re.sub(r"[-_—–]{3,}", "____", text)
    return re.sub(r"\bnotknown\b", "not known", text, flags=re.I).strip()


def suggested_tick(image, markers):
    """Find a single unusually thick ink stroke around the option labels."""
    from PIL import ImageFilter

    height = median(word[4] for word in markers)
    scores = []
    for label, word in enumerate(markers):
        _, x, y, width, h, _ = word
        # Include the margin where the short arm of a pen tick usually starts.
        box = (max(0, round(x-height*.8)), max(0, round(y+h/2-height*.85)),
               min(image.width, round(x+min(width, height*2.2)+height*.15)),
               min(image.height, round(y+h/2+height*.8)))
        patch = image.crop(box).convert("L")
        patch = patch.resize((max(1, round(patch.width*32/height)),
                              max(1, round(patch.height*32/height))))
        thick = patch.point(lambda v: 255 if v < 120 else 0).filter(ImageFilter.MinFilter(5))
        scores.append((thick.histogram()[255], label))
    scores.sort(reverse=True)
    strongest, label = scores[0]
    if strongest >= 38 and strongest > 2.5 * max(8, scores[1][0]):
        return chr(65 + label)
    return None


def read_choices(words, number, image):
    words = clean_words(words)
    anchors = {}
    for i, word in enumerate(words):
        marker = LABEL.fullmatch(word[0])
        # Sentence endings such as "of C." inside an answer are not labels.
        inside_line = any(
            previous[1] < word[1]
            and abs(center(previous) - center(word)) < min(previous[4], word[4]) * .5
            for previous in words[:i]
        )
        if marker and (
            (")" in word[0] or not inside_line)
            # "a current of 2 A." ends a stem with a unit, not an option label. A bracketed
            # label is never a unit, so only the bare form is checked.
            and (
                ")" in word[0]
                or not any(
                    previous[1] < word[1]
                    and abs(center(previous) - center(word)) < min(previous[4], word[4]) * .5
                    and re.search(r"\d$", previous[0])
                    for previous in words[:i]
                )
            )
        ):
            anchors[ord(marker[1]) - 65] = i
    # Real labels stand in the option column. A letter that merely ends a line of the stem is
    # not one, so keep only the labels that line up with the column the bracketed labels mark.
    bracketed = [i for i in anchors.values() if ")" in words[i][0]]
    if len(bracketed) >= 2:
        xs = sorted(words[i][1] for i in bracketed)
        tolerance = max(median(words[i][4] for i in bracketed) * 1.5, 12)
        columns = [xs[0], xs[-1]] if xs[-1] - xs[0] > image.width * .15 else [xs[len(xs) // 2]]
        anchors = {a: i for a, i in anchors.items()
                   if ")" in words[i][0]
                   or any(abs(words[i][1] - column) <= tolerance for column in columns)}
    # On marked papers, the fifth label can be obscured while its text survives.
    for i, word in enumerate(words[:-1]):
        if i and re.match(r"answer\W*\s*not\W*\s*known", phrase(words[i:i+4]), re.I):
            anchors.setdefault(4, i - 1)
    count = max(anchors, default=-1) + 1
    if count < 4:
        raise ValueError(f"Could not identify the answer choices for question {number}.")
    missing = set(range(count)) - anchors.keys()
    replacements = {}
    if missing:
        if len(anchors) < 2:
            raise ValueError(f"Insufficient option labels in question {number}.")
        h = median(words[i][4] for i in anchors.values())
        left = median([words[i][1] for a,i in anchors.items() if a%2 == 0] or [words[i][1] for i in anchors.values()])
        odd_x = [words[i][1] for a,i in anchors.items() if a%2]
        if not odd_x:
            # Both right-hand labels may be covered by pen. Look for the wide
            # gutter after a left-hand answer on the same printed row.
            for a,i in anchors.items():
                if a >= 4:
                    continue
                for j in range(i+2, len(words)):
                    w, prev = words[j], words[j-1]
                    if abs(center(w)-center(words[i])) > h:
                        break
                    if w[1]-prev[1]-prev[3] > h*2 and w[1]-left > image.width*.25:
                        odd_x.append(w[1])
                        break
        right = median(odd_x) if odd_x else left
        cols = 2 if right - left > image.width * .15 else 1
        steps = [(center(words[j])-center(words[i])) / (b//cols-a//cols)
                 for a,i in anchors.items() for b,j in anchors.items() if b//cols > a//cols]
        if not steps:
            raise ValueError(f"Could not locate the choice rows for question {number}.")
        step = median(steps)
        top = median(center(words[i]) - (a//cols)*step for a,i in anchors.items())
        for a in sorted(missing):
            x = right if a % cols else left
            y = top + (a//cols)*step
            near = [(abs(w[1]-x) + abs(center(w)-y), i) for i,w in enumerate(words)
                    if (x-h*3 < w[1] < x+h*1.7) and abs(center(w)-y) < step*.48 and i not in anchors.values()]
            if not near:
                raise ValueError(f"Could not locate choice {chr(65+a)} in question {number}.")
            i = min(near)[1]
            anchors[a] = i
            # A tick can fuse a label with the first word. Read the text column alone.
            offsets = [words[j+1][1] - words[j][1] for b,j in anchors.items()
                       if b not in missing and b%cols == a%cols and j+1 < len(words)
                       and abs(center(words[j+1])-center(words[j])) < h]
            if offsets:
                start = round(x + median(offsets) - h*.15)
                w = words[i]
                if w[1]+w[3] > start+h*.25:
                    from app.services.ocr import pytesseract
                    box = (start, max(0, int(y-h*.75)), min(image.width, w[1]+w[3]+3), int(y+h*.75))
                    replacements[a] = pytesseract.image_to_string(image.crop(box), config="--psm 7", timeout=20).strip()
    indices = [anchors[a] for a in range(count)]
    if indices != sorted(set(indices)):
        raise ValueError(f"Could not verify the choice order in question {number}.")
    stem = re.sub(rf"^.*?(?<!\d){number}[.,:)]+\s*", "", phrase(words[:indices[0]]), count=1)
    structured = matching_stem(words[:indices[0]])
    if structured:
        stem = re.sub(rf"^\s*{number}[.,:)]+\s*", "", structured)
    if "underlined" in stem.lower():
        target = underlined_terms(words[:indices[0]], image)
        if target:
            stem += f" (Underlined: {target})"
    choices = []
    for a,i in enumerate(indices):
        chunk = words[i+1:indices[a+1] if a+1<count else None]
        if a == count-1:
            # Exclude page furniture below the choices, keeping wrapped option lines.
            for k,w in enumerate(chunk[1:],1):
                if center(w)-center(chunk[k-1]) > max(words[i][4]*2.8, 30):
                    chunk = chunk[:k]
                    break
        value = (replacements.get(a, "") + " " + phrase(chunk)).strip()
        value = KEY.split(value, maxsplit=1)[0].strip()
        if re.match(r"^\W*Answer\W*not\W*known\b", value, re.I):
            value = "Answer not known"
        if not stem or not value:
            raise ValueError(f"Could not read all the text for question {number}.")
        choices.append(value)
    return stem, choices, suggested_tick(image, [words[i] for i in indices])


def hide_printed_answers(image, words):
    """Mask only word boxes belonging to explicit printed answer-key labels."""
    from PIL import ImageDraw

    text = " ".join(word[0] for word in words)
    matches = list(KEY.finditer(text))
    if not matches:
        return image
    cleaned = image.copy()
    draw = ImageDraw.Draw(cleaned)
    offset = 0
    for word, x, y, width, height, _ in words:
        end = offset + len(word)
        if any(offset < match.end() and end > match.start() for match in matches):
            draw.rectangle((x-2, y-2, x+width+2, y+height+2), fill="white")
        offset = end + 1
    return cleaned
