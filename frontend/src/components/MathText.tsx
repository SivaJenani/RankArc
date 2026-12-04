import { Fragment } from 'react';

function readGroup(text: string, start: number, opening = '{', closing = '}') {
  if (text[start] !== opening) return null;
  let depth = 1;
  for (let index = start + 1; index < text.length; index++) {
    if (text[index] === opening) depth++;
    if (text[index] === closing) depth--;
    if (depth === 0) return { value: text.slice(start + 1, index), end: index + 1 };
  }
  return null;
}

function spokenMath(text: string) {
  return text.replace(/\\sqrt|√/g, ' square root of ').replace(/\\frac/g, ' fraction ')
    .replace(/[{}]/g, ' ').replace(/\s+/g, ' ').trim();
}

export default function MathText({ text, depth = 0 }: { text: string; depth?: number }) {
  // OCR can flatten area and volume units to cm2, cm 2, or cm^2.
  text = text.replace(/\b(mm|cm|km|m)(?:\^\{?([23])\}?|[ \t]*([23])|([²³]))(?=$|[\s,;.)])/g,
    (_match, unit: string, exponent?: string, digit?: string, superscript?: string) =>
      `${unit}${(exponent ?? digit ?? superscript) === '2' || superscript === '²' ? '²' : '³'}`);
  const pattern = /\\frac|\\sqrt|√|\^|_/g;
  const parts = [];
  let position = 0;
  if (depth >= 12) return <>{text}</>;
  for (const match of text.matchAll(pattern)) {
    if (match.index! < position) continue;
    const start = match.index! + match[0].length;
    let group = readGroup(text, start);
    if (!group && (match[0] === '^' || match[0] === '√' || match[0] === '\\sqrt')) {
      group = readGroup(text, start, '(', ')');
      const simple = /^[+-]?\d+(?:\.\d+)?|^[a-zA-Zθπ]/.exec(text.slice(start));
      if (!group && simple) group = { value: simple[0], end: start + simple[0].length };
    }
    if (!group) continue;
    const denominator = match[0] === '\\frac' ? readGroup(text, group.end) : null;
    if (match[0] === '\\frac' && !denominator) continue;
    parts.push(<Fragment key={`text-${position}`}>{text.slice(position, match.index)}</Fragment>);
    const content = <MathText text={group.value} depth={depth + 1} />;
    parts.push(denominator
      ? <span key={`fraction-${match.index}`} className="inline-flex flex-col items-stretch align-middle text-center leading-tight mx-1 text-[0.85em]" role="math" aria-label={`${spokenMath(group.value)} over ${spokenMath(denominator.value)}`}>
          <span className="border-b border-current px-1 pb-0.5">{content}</span>
          <span className="px-1 pt-0.5"><MathText text={denominator.value} depth={depth + 1} /></span>
        </span>
      : match[0] === '\\sqrt' || match[0] === '√'
        ? <span key={`root-${match.index}`} className="inline-flex items-center align-middle" role="math" aria-label={`square root of ${spokenMath(group.value)}`}><span>√</span><span className="border-t border-current px-0.5">{content}</span></span>
        : match[0] === '_'
          ? <sub key={`subscript-${match.index}`}>{content}</sub>
          : <sup key={`power-${match.index}`}>{content}</sup>);
    position = denominator?.end ?? group.end;
  }
  parts.push(<Fragment key={`text-${position}`}>{text.slice(position)}</Fragment>);
  return <>{parts}</>;
}
