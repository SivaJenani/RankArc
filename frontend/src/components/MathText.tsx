import { Fragment } from 'react';

export default function MathText({ text }: { text: string }) {
  // A trailing area unit is commonly flattened by OCR into "cm 2".
  // Keep the unit explicit, including when the source already supplies cm².
  text = text.replace(/\b(mm|cm|km|m)(?:²|\^\{?2\}?|[ \t]*2)(?=$|[\n,;.)])/g, 'sq. $1');
  const pattern = /\^(?:\{([^{}\n]+)\}|\(([^()\n]+)\)|([+-]?\d+(?:\.\d+)?|[a-zA-Z]))|_\{([^{}\n]+)\}/g;
  const parts = [];
  let position = 0;
  for (const match of text.matchAll(pattern)) {
    parts.push(<Fragment key={`text-${position}`}>{text.slice(position, match.index)}</Fragment>);
    parts.push(match[4] !== undefined
      ? <sub key={`subscript-${match.index}`}>{match[4]}</sub>
      : <sup key={`power-${match.index}`}>{match[1] ?? match[2] ?? match[3]}</sup>);
    position = match.index! + match[0].length;
  }
  parts.push(<Fragment key={`text-${position}`}>{text.slice(position)}</Fragment>);
  return <>{parts}</>;
}
