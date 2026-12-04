import MathText from './MathText';

function EmbeddedLineAnswer({ number }: { number: number }) {
  return <figure className="m-0 flex flex-col items-center gap-1">
    <svg role="img" aria-label={`Answer figure ${number}`} viewBox="0 0 142 145"
      className="h-36 w-36 max-w-full text-fg" fill="none" stroke="currentColor"
      strokeWidth="1.6" strokeLinecap="square" strokeLinejoin="miter">
      <rect x="1" y="1" width="140" height="143" />
      {number === 1 && <>
        <path d="M32 129 V27 H58 V14 H80 V27 H112 V129 Z" />
        <path d="M48 27 V47 H32 M32 47 H59 V81 H47 V115 H95 V70 H77 V100 H47 M48 115 V129 M80 115 V129" />
      </>}
      {number === 2 && <>
        <path d="M28 126 V48 H54 V16 H72 V27 H86 V75 H100 V48 H113 V126 Z" />
        <path d="M54 38 H72 M72 16 V75 M86 27 V75 M59 92 H98 V116 H59 Z M78 92 V116" />
      </>}
      {number === 3 && <>
        <path d="M29 22 H64 V1 H111 V79 H95 V143 H79 V108 H49 V79 H29 V56 H64 V40 H29 Z" />
        <path d="M47 22 V40 M49 56 V108 M29 79 H111 M37 79 V100 H60 V108 M68 79 V96 H79 V79 M79 56 H95 V79" />
      </>}
      {number === 4 && <>
        <path d="M31 103 V7 H91 V82 H40 V34 H111 V64 H72 V20 H53 V34" />
        <path d="M35 34 V51 H53 V103 H91 M72 34 V64 M40 82 V103 H53 M31 103 H91 M53 103 V138 H91 V103 M53 120 H91" />
      </>}
    </svg>
    <figcaption className="text-sm text-muted">({number})</figcaption>
  </figure>;
}

function EmbeddedLineFigure() {
  return <div className="space-y-5">
    <div>
      <p className="font-semibold mb-2">Figure X</p>
      <svg role="img" aria-label="Figure X with a stepped line and two small rectangular ends"
        viewBox="0 0 142 145" className="h-40 w-40 text-fg" fill="none"
        stroke="currentColor" strokeWidth="1.6" strokeLinecap="square" strokeLinejoin="miter">
        <rect x="1" y="1" width="140" height="143" />
        <path d="M65 38 V13 H88 V39 H48 V53 H65 V131 H93 V117 H65" />
      </svg>
    </div>
    <div>
      <p className="font-semibold mb-2">Answer figures</p>
      <div className="grid grid-cols-2 gap-3 max-w-[620px] sm:grid-cols-4">
        {[1, 2, 3, 4].map(number => <EmbeddedLineAnswer key={number} number={number} />)}
      </div>
    </div>
  </div>;
}

function DiceDiagram({ faces, index }: { faces: [string, string, string]; index: number }) {
  const [top, left, right] = faces;
  return <figure className="m-0 flex flex-col items-center gap-1">
    <svg role="img" aria-label={`Dice position ${index + 1}: top ${top}, left ${left}, right ${right}`}
      viewBox="0 0 100 100" className="h-28 w-28 sm:h-32 sm:w-32 text-fg">
      <polygon points="50,3 94,26 50,49 6,26" fill="none" stroke="currentColor" strokeWidth="2" />
      <polygon points="6,26 50,49 50,96 6,73" fill="none" stroke="currentColor" strokeWidth="2" />
      <polygon points="50,49 94,26 94,73 50,96" fill="none" stroke="currentColor" strokeWidth="2" />
      <text x="50" y="30" textAnchor="middle" fontSize="16" fontWeight="700" fill="currentColor">{top}</text>
      <text x="28" y="68" textAnchor="middle" fontSize="16" fontWeight="700" fill="currentColor">{left}</text>
      <text x="72" y="68" textAnchor="middle" fontSize="16" fontWeight="700" fill="currentColor">{right}</text>
    </svg>
    <figcaption className="text-sm text-muted">({String.fromCharCode(97 + index)})</figcaption>
  </figure>;
}

function OddShape({ index }: { index: number }) {
  return <svg role="img" aria-label={`Figure ${String.fromCharCode(65 + index)}`} viewBox="0 0 100 90"
    className="h-24 w-24 text-fg" fill="none" stroke="currentColor" strokeWidth="1.5">
    {index === 0 && <><circle cx="50" cy="43" r="23" /><circle cx="50" cy="43" r="6" /></>}
    {index === 1 && <><polygon points="25,43 70,20 70,66" /><polygon points="45,43 54,38 54,48" /></>}
    {index === 2 && <><rect x="22" y="30" width="56" height="26" /><rect x="41" y="38" width="18" height="10" /></>}
    {index === 3 && <><polygon points="25,22 63,22 82,43 63,65 25,65" /><circle cx="51" cy="43" r="6" /></>}
  </svg>;
}

const symbolBoxes = [
  ['x', 'x', 'filled', 'empty'],
  ['filled', 'x', 'x', 'empty'],
  ['x', 'empty', 'filled', 'x'],
  ['x', 'filled', 'empty', 'x'],
];

function SymbolBox({ index }: { index: number }) {
  const positions = [[25, 25], [75, 25], [25, 75], [75, 75]];
  return <svg role="img" aria-label={`Figure ${String.fromCharCode(65 + index)}: ${symbolBoxes[index].join(', ')}`}
    viewBox="0 0 100 100" className="h-24 w-24 text-fg" fill="none" stroke="currentColor" strokeWidth="2">
    <rect x="2" y="2" width="96" height="96" />
    {symbolBoxes[index].map((symbol, position) => {
      const [x, y] = positions[position];
      return symbol === 'x'
        ? <g key={position} strokeWidth="3"><line x1={x-8} y1={y-8} x2={x+8} y2={y+8} />
            <line x1={x+8} y1={y-8} x2={x-8} y2={y+8} /></g>
        : <circle key={position} cx={x} cy={y} r="7" fill={symbol === 'filled' ? 'currentColor' : 'none'} />;
    })}
  </svg>;
}

function PaperFoldChoice({ index }: { index: number }) {
  const commonTop = [75, 125];
  const topDiamonds = index === 0 ? [[65, 82], [115, 82], [85, 108], [115, 108]]
    : index === 1 ? [[75, 82], [125, 82], [75, 108], [125, 108]]
    : index === 2 ? [[65, 82], [115, 82], [115, 108], [75, 158]]
    : [[75, 34], [125, 82], [125, 108], [75, 158]];
  const triangle = (x: number, y: number, down: boolean, key: string) =>
    <polygon key={key} points={down ? `${x-8},${y-8} ${x+8},${y-8} ${x},${y+9}`
      : `${x-8},${y+8} ${x+8},${y+8} ${x},${y-9}`} />;
  return <svg role="img" aria-label={`Paper fold option ${String.fromCharCode(65 + index)}`}
    viewBox="0 0 200 200" className="h-40 w-40 sm:h-48 sm:w-48 text-fg" fill="none" stroke="currentColor" strokeWidth="2.5">
    <circle cx="100" cy="100" r="94" />
    {commonTop.map(x => <rect key={`top-${x}`} x={x-15} y="53" width="30" height="12" />)}
    {commonTop.map(x => <rect key={`bottom-${x}`} x={x-15} y="132" width="30" height="12" />)}
    {index === 3 ? triangle(125, 38, true, 'top-right') : commonTop.map(x => triangle(x, 38, true, `triangle-${x}`))}
    {index === 2 ? <>{triangle(75, 121, true, 'bottom-left')}{triangle(125, 158, false, 'bottom-right')}</>
      : index === 3 ? <>{triangle(75, 83, false, 'middle-left')}{triangle(75, 121, true, 'bottom-left')}{triangle(125, 158, false, 'bottom-right')}</>
      : <>{triangle(75, 158, false, 'bottom-left')}{triangle(125, 158, false, 'bottom-right')}</>}
    {topDiamonds.map(([x, y], i) => <polygon key={i} points={`${x},${y-7} ${x+7},${y} ${x},${y+7} ${x-7},${y}`} />)}
  </svg>;
}

function PaperFoldDiagram() {
  return <div className="space-y-5">
    <svg role="img" aria-label="Fold the circle right, fold the half upward, then cut a triangle, rectangle and diamond from the quarter circle"
      viewBox="0 0 330 100" className="w-full max-w-sm h-28 text-fg" fill="none" stroke="currentColor" strokeWidth="1.7">
      <circle cx="45" cy="50" r="36" /><line x1="45" y1="14" x2="45" y2="86" />
      <path d="M52 50h16m-6-6 6 6-6 6" />
      <path d="M83 50h20m-6-5 6 5-6 5" />
      <path d="M125 14A36 36 0 1 1 125 86" /><path d="M125 14A36 36 0 0 0 125 86" strokeDasharray="5 4" />
      <line x1="125" y1="14" x2="125" y2="86" /><line x1="125" y1="50" x2="161" y2="50" />
      <path d="M140 65V46m-5 5 5-5 5 5" />
      <path d="M173 50h20m-6-5 6 5-6 5" />
      <path d="M245 14A36 36 0 0 1 281 50H245Z" />
      <path d="M245 14A36 36 0 1 0 281 50" strokeDasharray="5 4" />
      <polygon points="257,26 269,26 263,37" /><rect x="254" y="42" width="19" height="8" />
      <polygon points="262,58 268,64 262,70 256,64" />
    </svg>
    <div className="grid grid-cols-2 gap-3 max-w-lg" aria-label="Unfolded paper choices">
      {[0, 1, 2, 3].map(index => <figure key={index} className="m-0 flex flex-col items-center">
        <PaperFoldChoice index={index} />
        <figcaption className="text-sm text-muted">({String.fromCharCode(65 + index)})</figcaption>
      </figure>)}
    </div>
  </div>;
}

type FigureShape = 'circle' | 'triangle' | 'square' | 'hexagon' | 'pentagon' | 'diamond';

function Shape({ kind, x, y, size }: { kind: FigureShape; x: number; y: number; size: number }) {
  if (kind === 'circle') return <circle cx={x} cy={y} r={size / 2} />;
  if (kind === 'square') return <rect x={x-size/2} y={y-size/2} width={size} height={size} />;
  const points: Record<Exclude<FigureShape, 'circle' | 'square'>, string> = {
    triangle: `${x},${y-size/2} ${x+size/2},${y+size/2} ${x-size/2},${y+size/2}`,
    hexagon: `${x},${y-size/2} ${x+size/2},${y-size/4} ${x+size/2},${y+size/4} ${x},${y+size/2} ${x-size/2},${y+size/4} ${x-size/2},${y-size/4}`,
    pentagon: `${x},${y-size/2} ${x+size/2},${y-size/6} ${x+size/2},${y+size/2} ${x-size/2},${y+size/2} ${x-size/2},${y-size/6}`,
    diamond: `${x},${y-size/2} ${x+size/2},${y} ${x},${y+size/2} ${x-size/2},${y}`,
  };
  return <polygon points={points[kind]} />;
}

function AnalogyFigure({ outer, inner, stacked, label }: {
  outer?: FigureShape; inner?: FigureShape; stacked: boolean; label: string;
}) {
  return <figure className="m-0 flex flex-col items-center gap-1">
    <svg role="img" aria-label={outer && inner ? `${label}: ${outer} ${stacked ? 'above' : 'around'} ${inner}` : `${label}: missing figure`}
      viewBox="0 0 70 70" className="h-16 w-16 sm:h-20 sm:w-20 text-fg" fill="none" stroke="currentColor" strokeWidth="2">
      <rect x="2" y="2" width="66" height="66" />
      {outer && inner ? stacked
        ? <><Shape kind={outer} x={35} y={26} size={32} /><Shape kind={inner} x={35} y={54} size={17} /></>
        : <><Shape kind={outer} x={35} y={35} size={45} /><Shape kind={inner} x={35} y={36} size={17} /></>
        : <text x="35" y="46" textAnchor="middle" fontSize="34" stroke="none" fill="currentColor">?</text>}
    </svg>
    <figcaption className="text-sm text-muted">{label}</figcaption>
  </figure>;
}

function AnalogyDiagram({ stacked }: { stacked: boolean }) {
  const question: Array<[FigureShape?, FigureShape?]> = stacked
    ? [['square', 'triangle'], ['triangle', 'square'], ['pentagon', 'square'], []]
    : [['circle', 'triangle'], ['triangle', 'circle'], ['hexagon', 'square'], []];
  const choices: Array<[FigureShape, FigureShape]> = stacked
    ? [['triangle', 'pentagon'], ['hexagon', 'diamond'], ['circle', 'pentagon'], ['pentagon', 'triangle'], ['square', 'pentagon']]
    : [['square', 'hexagon'], ['square', 'triangle'], ['triangle', 'hexagon'], ['triangle', 'triangle'], ['hexagon', 'hexagon']];
  return <div className="space-y-4">
    <div>
      <p className="text-sm font-semibold mb-2">Question figures</p>
      <div className="flex flex-wrap gap-3">{question.map(([outer, inner], index) =>
        <AnalogyFigure key={index} outer={outer} inner={inner} stacked={stacked} label={`(${['i', 'ii', 'iii', 'iv'][index]})`} />)}</div>
    </div>
    <div>
      <p className="text-sm font-semibold mb-2">Answer figures</p>
      <div className="flex flex-wrap gap-3">{choices.map(([outer, inner], index) =>
        <AnalogyFigure key={index} outer={outer} inner={inner} stacked={stacked} label={`(${String.fromCharCode(65+index)})`} />)}</div>
    </div>
  </div>;
}

function PatternQuarter({ index }: { index: number }) {
  const letter = String.fromCharCode(65 + index);
  return <figure className="m-0 flex flex-col items-center gap-1">
    <img src={`/diagrams/paper20-q13-${letter.toLowerCase()}.png`}
      alt={`Answer figure ${letter} from the uploaded paper`} width="492" height="576"
      className="h-40 w-auto max-w-full object-contain" loading="lazy" />
    <figcaption className="text-sm text-muted">({letter})</figcaption>
  </figure>;
}

function PatternCompletionDiagram() {
  return <div className="space-y-4">
    <div>
      <p className="text-sm font-semibold mb-2">Figure X</p>
      <img src="/diagrams/paper20-q13-figure-x.png"
        alt="Figure X from the uploaded paper, with a missing quarter" width="846" height="966"
        className="h-56 w-auto max-w-full object-contain" />
    </div>
    <div>
      <p className="text-sm font-semibold mb-2">Answer figures</p>
      <div className="grid grid-cols-2 gap-3 max-w-sm">{[0,1,2,3].map(index => <PatternQuarter key={index} index={index} />)}</div>
    </div>
  </div>;
}

function SourceDiagram({ name }: { name: 'paper20-q2' | 'paper20-q20' | 'paper20-q21' | 'paper20-q23' }) {
  const questionLabels = name === 'paper20-q2' ? ['question']
    : name === 'paper20-q23' ? ['x'] : ['i', 'ii', 'iii', 'iv'];
  const answerLabels = name === 'paper20-q23' ? ['a', 'b', 'c', 'd']
    : name === 'paper20-q2' ? ['a', 'b', 'c', 'd'] : ['a', 'b', 'c', 'd', 'e'];
  const figure = (label: string, caption: string) => <figure key={label} className="m-0 flex flex-col items-center gap-1">
    <img src={`/diagrams/${name}-${label}.png`} alt={`${caption} diagram`}
      className="h-36 w-auto max-w-full object-contain" loading="lazy" />
    <figcaption className="text-sm text-muted">{caption}</figcaption>
  </figure>;
  return <div className="space-y-4">
    <div>
      <p className="mb-2 text-sm font-semibold">{name === 'paper20-q23' ? 'Figure X' : 'Question figures'}</p>
      <div className="flex flex-wrap gap-3">{questionLabels.map(label => figure(label,
        label === 'question' || label === 'x' ? '' : `(${label})`))}</div>
    </div>
    <div>
      <p className="mb-2 text-sm font-semibold">Answer figures</p>
      <div className="flex flex-wrap gap-3">{answerLabels.map((label, index) => figure(label,
        name === 'paper20-q23' ? `(${index + 1})` : `(${label.toUpperCase()})`))}</div>
    </div>
  </div>;
}

export interface MatchRow {
  letter: string;
  left: string;
  right: string;
}

export function isSourceImageChoice(choice: string): boolean {
  return /^Option \([A-E]\) in the source image$/i.test(choice.trim());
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
    rows, headers: headers.length === 2 ? headers : [] };
}

export function matchingChoice(text: string, choice: string): string {
  if (isSourceImageChoice(choice)) return '';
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

export function formatQuestionLines(text: string): string {
  if (/(?:^|\s)1\.\s+[A-Z]/.test(text) && /(?:^|\s)2\.\s+[A-Z]/.test(text)) {
    text = text.replace(/[ \t]+(?=[1-9]\.\s+[A-Z])/g, '\n');
  }
  if (/(?:^|\s)P:\s/.test(text) && /(?:^|\s)Q:\s/.test(text)) {
    text = text.replace(/[ \t]+(?=(?:P|Q|R|S\d*):[ \t])/g, '\n');
  }
  return text
    .replace(/[ \t]+(?=\((?:i|ii|iii|iv|v|vi|vii|viii|ix|x)\)[ \t])/gi, '\n')
    .replace(/[ \t]+(?=(?:Exceptions:|Exception \([A-D]\):|Case:))/g, '\n')
    .replace(/(Statements:)[ \t]*([\s\S]*?)(?=Conclusions:)/gi, (_match, heading: string, body: string) =>
      heading + '\n' + body.trim().replace(/(?<=[.!?])[ \t]+(?=[A-Z])/g, '\n') + '\n')
    .replace(/[ \t]+(?=(?:Statements|Conclusions):)/gi, '\n')
    .replace(/(Conclusions:)[ \t]*/gi, '$1\n')
    .replace(/[ \t]+(?=(?:I|II|III|IV|V)\.[ \t])/g, '\n');
}

export default function QuestionContent({ text }: { text: string }) {
  const passage = /^\[passage\]([\s\S]*?)\[\/passage\]\s*/.exec(text);
  if (passage) return <div className="space-y-5">
    <section aria-label="Reading passage" className="rounded-xl border border-fg/15 bg-fg/5 p-4 sm:p-5">
      <h3 className="mb-3 text-base font-bold">Reading passage</h3>
      <p className="max-w-[85ch] whitespace-pre-line text-base font-normal leading-relaxed"><MathText text={passage[1].trim()} /></p>
    </section>
    <QuestionContent text={text.slice(passage[0].length)} />
  </div>;
  const original = /\[source-diagram:(paper20-q(?:2|20|21|23))\]/.exec(text);
  if (original) return <div className="space-y-4">
    {text.slice(0, original.index).trim() && <QuestionContent text={text.slice(0, original.index).trim()} />}
    <SourceDiagram name={original[1] as 'paper20-q2' | 'paper20-q20' | 'paper20-q21' | 'paper20-q23'} />
    {text.slice(original.index + original[0].length).trim() &&
      <QuestionContent text={text.slice(original.index + original[0].length).trim()} />}
  </div>;
  const embeddedMarker = '[figures:embedded-line]';
  if (text.includes(embeddedMarker)) return <div className="space-y-4">
    <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.split(embeddedMarker)[0].trim()} /></p>
    <EmbeddedLineFigure />
  </div>;
  const dataChart = /\[(pie|bar)\]([\s\S]*?)\[\/\1\]/.exec(text);
  if (dataChart) {
    const rows = dataChart[2].trim().split(/\r?\n/).map(row => row.split('|').map(value => value.trim()));
    const values = rows.map(row => Number(row[1]));
    if (rows.length >= 2 && rows.every(row => row.length === 2) && values.every(value => Number.isFinite(value) && value >= 0)) {
      const labels = rows.map(row => row[0]);
      const total = values.reduce((sum, value) => sum + value, 0);
      const colors = ['#52d71f', '#2c9e54', '#68bce1', '#e3b63c', '#ad82dc', '#ed7869', '#8092af'];
      let offset = 0;
      const slices = values.map((value, index) => {
        const start = offset;
        offset += value / total;
        const point = (fraction: number) => {
          const angle = (fraction - .25) * 2 * Math.PI;
          return [160 + 90 * Math.cos(angle), 115 + 90 * Math.sin(angle)];
        };
        const [x0, y0] = point(start);
        const [x1, y1] = point(offset);
        return <path key={index} d={`M 160 115 L ${x0} ${y0} A 90 90 0 ${value / total > .5 ? 1 : 0} 1 ${x1} ${y1} Z`}
          fill={colors[index % colors.length]} stroke="var(--color-card, white)" strokeWidth="2" />;
      });
      return <div className="space-y-4">
        <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.slice(0, dataChart.index).trim()} /></p>
        {dataChart[1] === 'pie'
          ? <div className="flex flex-wrap items-center gap-5"><svg role="img" aria-label={`Pie chart: ${rows.map(row => row.join(' ')).join(', ')}`} viewBox="0 0 320 230" className="w-72 max-w-full">{slices}</svg>
              <ul className="space-y-1">{rows.map((row, index) => <li key={index} className="flex items-center gap-2"><span className="inline-block h-3 w-3 rounded-sm" style={{ backgroundColor: colors[index % colors.length] }} />{row[0]}: {row[1]}%</li>)}</ul></div>
          : <svg role="img" aria-label={`Bar chart: ${rows.map(row => row.join(' ')).join(', ')}`} viewBox="0 0 590 290" className="w-full max-w-2xl text-fg">
              {[0, 10, 20, 30, 40].map(value => <g key={value}><line x1="42" x2="580" y1={230-value*5} y2={230-value*5} stroke="currentColor" opacity=".2" /><text x="34" y={235-value*5} textAnchor="end" fill="currentColor" fontSize="12">{value}</text></g>)}
              {values.map((value, index) => <g key={index}><rect x={65+index*102} y={230-value*5} width="62" height={value*5} fill="currentColor" /><text x={96+index*102} y={222-value*5} textAnchor="middle" fill="currentColor" fontSize="13">{value}</text><text x={96+index*102} y="252" textAnchor="middle" fill="currentColor" fontSize="13">{labels[index]}</text></g>)}
            </svg>}
        <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.slice(dataChart.index + dataChart[0].length).trim()} /></p>
      </div>;
    }
  }
  const histogramMarker = '[chart:task-times]';
  if (text.includes(histogramMarker)) {
    const values = [20, 28, 15, 20, 8, 15, 14];
    const labels = ['8–9', '9–13', '13–18', '18–24', '24–31', '31–40', '40–50'];
    return <div className="space-y-4">
      <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.split(histogramMarker)[0].trim()} /></p>
      <svg role="img" aria-label="Employee task time histogram: 8 to 9 minutes 20 employees, 9 to 13 minutes 28, 13 to 18 minutes 15, 18 to 24 minutes 20, 24 to 31 minutes 8, 31 to 40 minutes 15, 40 to 50 minutes 14" viewBox="0 0 620 310" className="w-full max-w-3xl text-fg">
        <text x="310" y="22" textAnchor="middle" fill="currentColor" fontSize="17">Number of Employees</text>
        {[0, 5, 10, 15, 20, 25, 30].map(value => <g key={value}><line x1="50" x2="600" y1={250-value*7} y2={250-value*7} stroke="currentColor" opacity="0.2" /><text x="40" y={255-value*7} textAnchor="end" fill="currentColor" fontSize="12">{value}</text></g>)}
        {values.map((value, index) => <g key={index}><rect x={60+index*77} y={250-value*7} width="73" height={value*7} fill="currentColor" opacity="0.7" /><text x={96+index*77} y={244-value*7} textAnchor="middle" fill="currentColor" fontSize="12">{value}</text><text x={96+index*77} y="269" textAnchor="middle" fill="currentColor" fontSize="12">{labels[index]}</text></g>)}
        <text x="310" y="298" textAnchor="middle" fill="currentColor" fontSize="13">Time (minutes)</text>
      </svg>
      <p><MathText text={text.split(histogramMarker)[1].trim()} /></p>
    </div>;
  }
  const chartMarker = '[chart:phone-battery]';
  if (text.includes(chartMarker)) {
    const values = [5, 12, 20, 18, 10, 5];
    const labels = ['0–5', '5–10', '10–15', '15–20', '20–25', '25–30'];
    const points = values.map((value, index) => `${64 + index * 80},${230 - value * 8}`).join(' ');
    return <div className="space-y-4">
      <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.split(chartMarker)[0].trim()} /></p>
      <svg role="img" aria-label="Battery life frequency polygon: 0 to 5 hours 5 phones, 5 to 10 hours 12, 10 to 15 hours 20, 15 to 20 hours 18, 20 to 25 hours 10, 25 to 30 hours 5" viewBox="0 0 510 290" className="w-full max-w-2xl text-fg">
        <text x="255" y="22" textAnchor="middle" fill="currentColor" fontSize="16">Number of Phones</text>
        {[0, 5, 10, 15, 20, 25].map(value => <g key={value}><line x1="48" x2="480" y1={230-value*8} y2={230-value*8} stroke="currentColor" opacity="0.18" /><text x="38" y={235-value*8} textAnchor="end" fill="currentColor" fontSize="12">{value}</text></g>)}
        <polyline points={points} fill="none" stroke="currentColor" strokeWidth="3" />
        {values.map((value, index) => <g key={index}><circle cx={64+index*80} cy={230-value*8} r="5" fill="currentColor" /><text x={64+index*80} y="251" textAnchor="middle" fill="currentColor" fontSize="12">{labels[index]}</text></g>)}
        <text x="255" y="277" textAnchor="middle" fill="currentColor" fontSize="13">Battery life (hours)</text>
      </svg>
      {text.split(chartMarker)[1].trim() && <p><MathText text={text.split(chartMarker)[1].trim()} /></p>}
    </div>;
  }
  const patternMarker = '[figures:pattern-quarter]';
  if (text.includes(patternMarker)) return <div className="space-y-4">
    <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.split(patternMarker)[0].trim()} /></p>
    <PatternCompletionDiagram />
  </div>;
  const analogyMatch = /\[figures:analogy-(nested|stacked)\]/.exec(text);
  if (analogyMatch) return <div className="space-y-4">
    <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.slice(0, analogyMatch.index).trim()} /></p>
    <AnalogyDiagram stacked={analogyMatch[1] === 'stacked'} />
  </div>;
  if (text.startsWith('[missing-stimulus]')) return <div className="space-y-2">
    <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.slice('[missing-stimulus]'.length).trim()} /></p>
  </div>;
  const foldMarker = '[figures:paper-fold]';
  if (text.includes(foldMarker)) return <div className="space-y-4">
    <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.split(foldMarker)[0].trim()} /></p>
    <PaperFoldDiagram />
  </div>;
  const tableStart = text.indexOf('[table]');
  const tableEnd = text.indexOf('[/table]', tableStart + 7);
  if (tableStart >= 0 && tableEnd > tableStart) {
    const rows = text.slice(tableStart + 7, tableEnd).trim().split(/\r?\n/)
      .map(row => row.split('|').map(cell => cell.trim()));
    if (rows.length >= 2 && rows[0].length >= 2 && rows.every(row => row.length === rows[0].length)) {
      return <div className="space-y-4">
        <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={formatQuestionLines(text.slice(0, tableStart).trim())} /></p>
        <div className="max-w-full overflow-x-auto">
          <table className="border-collapse text-center font-semibold" aria-label="Question table">
            <thead><tr>{rows[0].map((cell, index) => <th key={index} scope="col" className="border border-fg/60 px-4 py-2 bg-fg/5">{cell}</th>)}</tr></thead>
            <tbody>{rows.slice(1).map((row, index) => <tr key={index}>{row.map((cell, column) =>
              column === 0
                ? <th key={column} scope="row" className="border border-fg/60 px-4 py-2 bg-fg/5">{cell}</th>
                : <td key={column} className="border border-fg/60 px-4 py-2">{cell}</td>)}</tr>)}</tbody>
          </table>
        </div>
      </div>;
    }
  }
  const figureMatch = /\[figures:(odd-shapes|symbol-boxes)\]/.exec(text);
  if (figureMatch) {
    const Figure = figureMatch[1] === 'odd-shapes' ? OddShape : SymbolBox;
    return <div className="space-y-4">
      <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={formatQuestionLines(text.slice(0, figureMatch.index).trim())} /></p>
      <div className="grid grid-cols-2 gap-4 max-w-md sm:grid-cols-4" aria-label="Answer figures">
        {[0, 1, 2, 3].map(index => <figure key={index} className="m-0 flex flex-col items-center gap-1">
          <Figure index={index} /><figcaption className="text-sm text-muted">({String.fromCharCode(65 + index)})</figcaption>
        </figure>)}
      </div>
    </div>;
  }
  const diceStart = text.indexOf('[dice]');
  const diceEnd = text.indexOf('[/dice]', diceStart + 6);
  if (diceStart >= 0 && diceEnd > diceStart) {
    const faces = text.slice(diceStart + 6, diceEnd).trim().split(/\r?\n/)
      .map(row => row.split('|').map(value => value.trim()));
    if (faces.length > 0 && faces.every(row => row.length === 3 && row.every(Boolean))) {
      return <div className="space-y-4">
        <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={formatQuestionLines(text.slice(0, diceStart).trim())} /></p>
        <div className="flex flex-wrap gap-6 sm:gap-10" aria-label="Dice positions">
          {faces.map((row, index) => <DiceDiagram key={index} faces={row as [string, string, string]} index={index} />)}
        </div>
        {text.slice(diceEnd + 7).trim() && <QuestionContent text={text.slice(diceEnd + 7).trim()} />}
      </div>;
    }
  }
  const matrixStart = text.indexOf('[matrix]');
  const matrixEnd = text.indexOf('[/matrix]', matrixStart + 8);
  if (matrixStart >= 0 && matrixEnd > matrixStart) {
    const rows = text.slice(matrixStart + 8, matrixEnd).trim().split(/\r?\n/).map(row => row.trim().split(/\s+/));
    if (rows.length >= 2 && rows.every(row => row.length === rows[0].length && row.length >= 2)) {
      return <div className="space-y-4">
        <p className="max-w-[85ch] whitespace-pre-line break-words"><MathText text={text.slice(0, matrixStart).trim()} /></p>
        <table aria-label="Number matrix" className="border-collapse text-center font-semibold">
          <tbody>{rows.map((row, index) => <tr key={index}>{row.map((value, column) =>
            <td key={column} className="border border-fg/60 px-4 py-2 min-w-12"><MathText text={value.trim()} /></td>)}</tr>)}</tbody>
        </table>
      </div>;
    }
  }
  const sections = text.split(/\n\s*\n/);
  if (sections.length > 1) return <div className="space-y-4">{sections.map((part, index) =>
    <QuestionContent key={index} text={part} />)}</div>;
  const match = matchingLists(text);
  if (!match) return <span className="block max-w-[85ch] whitespace-pre-line break-words"><MathText text={formatQuestionLines(text)} /></span>;
  return <div className="min-w-0 space-y-3">
    <p><MathText text={match.title} /></p>
    <table aria-label="Lists to match" className="w-full table-fixed border-collapse text-left text-sm">
      {match.headers.length > 0 && <thead><tr>{match.headers.map(label =>
        <th key={label} scope="col" className="border border-fg/20 bg-fg/5 px-3 py-2">{label}</th>)}</tr></thead>}
      <tbody>{match.rows.map(({ letter, left, right }, i) => <tr key={letter}>
        <td className="border border-fg/20 px-3 py-2 align-top"><b>({letter})</b> <MathText text={left} /></td>
        <td className="border border-fg/20 px-3 py-2 align-top"><b>{i+1}.</b> <MathText text={right} /></td>
      </tr>)}</tbody>
    </table>
  </div>;
}
