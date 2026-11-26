import MathText from './MathText';

export interface MatchRow {
  letter: string;
  left: string;
  right: string;
}

export function matchingLists(text: string) {
  text = text.split(/\n\s*\n/)[0];
  const first = /\(a\)\s*/i.exec(text);
  if (!first) return null;
  const title = text.slice(0, first.index).trim().replace(/\s+(?:Column A\s+Column B|A\s+B)\s*$/i, '');
  // Require both row markers in sequence. Some scanned parentheses lose their letter.
  const body = text.slice(first.index);
  const markers = [...body.matchAll(/\(([a-h@]?)\)\s*/gi)];
  const rows: MatchRow[] = [];
  for (let i = 0; i < markers.length; i++) {
    const marker = markers[i];
    const letter = String.fromCharCode(97 + i);
    if (marker[1] && marker[1] !== '@' && marker[1].toLowerCase() !== letter) break;
    const row = body.slice(marker.index! + marker[0].length, markers[i+1]?.index);
    const separator = new RegExp('(?:^|\\s)' + (i+1) + '[.)]\\s+').exec(row);
    if (!separator) return null;
    const left = row.slice(0, separator.index).trim();
    const right = row.slice(separator.index + separator[0].length).trim();
    if (!left || !right) return null;
    rows.push({ letter, left, right });
  }
  if (rows.length < 2) return null;
  const titleLines = title.split('\n');
  const headers = titleLines[titleLines.length-1].split('\t');
  return { title: headers.length === 2 ? titleLines.slice(0,-1).join('\n') : title,
    rows, headers: headers.length === 2 ? headers : ['Column A', 'Column B'] };
}

export function matchingChoice(text: string, choice: string): string {
  const match = matchingLists(text);
  const translations = choice.trim().split(/\n+/);
  if (translations.length > 1 && translations.every(value => value.trim() === translations[0].trim())) {
    return matchingChoice(text, translations[0]);
  }
  const values = choice.trim().split(/\s+/);
  if (!match || values.length !== match.rows.length ||
      !values.every(v => /^\d+$/.test(v) && Number(v) >= 1 && Number(v) <= values.length)) return choice;
  return values.map((v, i) => '(' + match.rows[i].letter + ') ' + v).join('   ·   ');
}

export default function QuestionContent({ text }: { text: string }) {
  const sections = text.split(/\n\s*\n/);
  if (sections.length > 1) return <div className="space-y-4">{sections.map((part, index) =>
    <QuestionContent key={index} text={part} />)}</div>;
  const match = matchingLists(text);
  if (!match) return <span className="block max-w-[85ch] whitespace-pre-line break-words"><MathText text={text} /></span>;
  return <div className="min-w-0 space-y-3">
    <p><MathText text={match.title} /></p>
    <table aria-label="Lists to match" className="w-full table-fixed border-collapse text-left text-sm">
      <thead><tr>{match.headers.map(label =>
        <th key={label} scope="col" className="border border-fg/20 bg-fg/5 px-3 py-2">{label}</th>)}</tr></thead>
      <tbody>{match.rows.map(({ letter, left, right }, i) => <tr key={letter}>
        <td className="border border-fg/20 px-3 py-2 align-top"><b>({letter})</b> <MathText text={left} /></td>
        <td className="border border-fg/20 px-3 py-2 align-top"><b>{i+1}.</b> <MathText text={right} /></td>
      </tr>)}</tbody>
    </table>
  </div>;
}
