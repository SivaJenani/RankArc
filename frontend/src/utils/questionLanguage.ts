export type QuestionLanguage = 'both' | 'first' | 'second';

// Existing uploads store both translations in a single text field.
export function splitQuestionLanguages(text: string): [string, string] | null {
  const script = /[\u0900-\u097f\u0b80-\u0bff]/;
  const firstScript = text.search(script);
  if (firstScript < 0 || !/[a-zA-Z]{2}/.test(text.slice(0, firstScript))) return null;

  // Prefer an explicit paragraph or sentence boundary. This retains Latin
  // names and formulas at the beginning of the second translation.
  const prefix = text.slice(0, firstScript);
  const boundary = Math.max(prefix.lastIndexOf('\n'), prefix.lastIndexOf('?'));
  let start = boundary >= 0 ? boundary + 1 : firstScript;
  if (boundary < 0) {
    // Parenthesized translations are common in answer choices.
    const opening = prefix.lastIndexOf('(');
    if (opening >= 0 && !prefix.slice(opening).includes(')')) start = opening;
  }
  const first = text.slice(0, start).trim();
  const second = text.slice(start).trim();
  if (!first || !second) return null;
  return [first, second];
}

export function questionLanguageText(text: string, language: QuestionLanguage): string {
  if (language === 'both') return text;
  const parts = splitQuestionLanguages(text);
  return parts ? parts[language === 'first' ? 0 : 1] : text;
}
