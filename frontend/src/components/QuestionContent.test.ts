import { expect, test } from 'vitest';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import QuestionContent, { formatQuestionLines, matchingChoice } from './QuestionContent';

test('shows the shared comprehension passage before its question', () => {
  const html = renderToStaticMarkup(createElement(QuestionContent, {
    text: '[passage]Sue and Johnsy lived together. Behrman painted the last leaf.[/passage]\nWho painted the leaf?',
  }));
  expect(html).toContain('aria-label="Reading passage"');
  expect(html).toContain('Sue and Johnsy lived together.');
  expect(html).toContain('Who painted the leaf?');
  expect(html.indexOf('Behrman painted')).toBeLessThan(html.indexOf('Who painted'));
  expect(html).not.toContain('[passage]');
});

test('puts numbered statements on separate lines without splitting decimals', () => {
  const text = 'Arrange the sentences. 1. First sentence ends. 2. Second has 1.5 units. 3. Third ends.';
  expect(formatQuestionLines(text)).toBe(
    'Arrange the sentences.\n1. First sentence ends.\n2. Second has 1.5 units.\n3. Third ends.',
  );
});

test('separates labeled sentence parts while keeping the source labels', () => {
  const text = 'Rearrange the parts. P: First fragment Q: second fragment R: third fragment S: fourth fragment S5: fixed ending.';
  expect(formatQuestionLines(text)).toBe(
    'Rearrange the parts.\nP: First fragment\nQ: second fragment\nR: third fragment\nS: fourth fragment\nS5: fixed ending.',
  );
});

test('does not display placeholder option text as if it were an answer', () => {
  expect(matchingChoice('Question with source image', 'Option (B) in the source image')).toBe('');
});

test('renders dice positions as accessible vector shapes without source-image text', () => {
  const text = 'Find the opposite face.\n[dice]\n15|17|16\n14|15|12\n[/dice]';
  const html = renderToStaticMarkup(createElement(QuestionContent, { text }));
  expect(html.match(/<svg /g)).toHaveLength(2);
  expect(html).toContain('top 15, left 17, right 16');
  expect(html).toContain('top 14, left 15, right 12');
  expect(html).not.toContain('[dice]');
  expect(html).not.toContain('<img');
});

test('renders comparison diagrams as native SVG with labeled figures', () => {
  for (const type of ['odd-shapes', 'symbol-boxes']) {
    const html = renderToStaticMarkup(createElement(QuestionContent, { text: `Choose the different figure.\n[figures:${type}]` }));
    expect(html.match(/<svg /g)).toHaveLength(4);
    expect(html).toContain('Figure A');
    expect(html).toContain('Figure D');
    expect(html).not.toContain('<img');
  }
});

test('renders a numbered question table with accessible headers', () => {
  const text = 'Which columns are related?\n[table]\nRow|I|II\n1|8|16\n2|6|12\n[/table]';
  const html = renderToStaticMarkup(createElement(QuestionContent, { text }));
  expect(html).toContain('aria-label="Question table"');
  expect(html).toContain('scope="col"');
  expect(html).toContain('scope="row"');
  expect(html).not.toContain('[table]');
});

test('renders paper folding and answer figures without a raster image', () => {
  const html = renderToStaticMarkup(createElement(QuestionContent,
    { text: 'Choose the unfolded paper.\n[figures:paper-fold]' }));
  expect(html.match(/<svg /g)).toHaveLength(5);
  expect(html).toContain('Fold the circle right');
  expect(html).toContain('Paper fold option D');
  expect(html).not.toContain('<img');
});

test('shows the printed prompt without exposing the missing-stimulus marker', () => {
  const html = renderToStaticMarkup(createElement(QuestionContent,
    { text: '[missing-stimulus] What comes next?' }));
  expect(html).toContain('What comes next?');
  expect(html).not.toContain('[missing-stimulus]');
});

test('renders complete analogy diagrams with question and answer figures', () => {
  for (const type of ['nested', 'stacked']) {
    const html = renderToStaticMarkup(createElement(QuestionContent,
      { text: `Complete the analogy.\n[figures:analogy-${type}]` }));
    expect(html.match(/<svg /g)).toHaveLength(9);
    expect(html).toContain('Question figures');
    expect(html).toContain('Answer figures');
    expect(html).toContain('(E)');
    expect(html).not.toContain('<img');
  }
});

test('renders the original pattern figure and all answer figures from the PDF', () => {
  const html = renderToStaticMarkup(createElement(QuestionContent,
    { text: 'Complete Figure X.\n[figures:pattern-quarter]' }));
  expect(html.match(/<img /g)).toHaveLength(5);
  expect(html).toContain('/diagrams/paper20-q13-figure-x.png');
  expect(html).toContain('Answer figure D from the uploaded paper');
  expect(html).not.toContain('<svg');
});

test('uses the printed PDF for intricate figures on this paper', () => {
  for (const question of [2, 20, 21, 23]) {
    const html = renderToStaticMarkup(createElement(QuestionContent, {
      text: `Compare the figures.\n[source-diagram:paper20-q${question}]`,
    }));
    expect(html).toContain(`/diagrams/paper20-q${question}-original.png`);
    expect(html).toContain(`question ${question} from the uploaded PDF`);
    expect(html).not.toContain('[source-diagram:');
    expect(html).not.toContain('<svg');
  }
});

test('renders the paper charts with their source values as accessible vectors', () => {
  for (const [marker, value] of [['phone-battery', '10 to 15 hours 20'], ['task-times', '13 to 18 minutes 15']]) {
    const html = renderToStaticMarkup(createElement(QuestionContent,
      { text: `Read the chart. [chart:${marker}] Find the total.` }));
    expect(html).toContain(value);
    expect(html).toContain('<svg');
    expect(html).not.toContain('[chart:');
    expect(html).not.toContain('<img');
  }
});

test('renders reusable pie and bar chart data without source images', () => {
  for (const [type, data, label] of [
    ['pie', 'Education|25\nAgriculture|10', 'Education: 25%'],
    ['bar', 'Monday|15\nTuesday|25', 'Monday 15'],
  ]) {
    const html = renderToStaticMarkup(createElement(QuestionContent,
      { text: `Study the chart.\n[${type}]\n${data}\n[/${type}]\nFind the answer.` }));
    expect(html).toContain('<svg');
    expect(html).toContain(label);
    expect(html).toContain('Find the answer.');
    expect(html).not.toContain(`<${type}>`);
    expect(html).not.toContain('<img');
  }
});

test('renders the embedded line figures as clean SVG geometry', () => {
  const html = renderToStaticMarkup(createElement(QuestionContent,
    { text: 'Which answer figure contains Figure X?\n[figures:embedded-line]' }));
  expect(html.match(/<svg /g)).toHaveLength(5);
  expect(html).toContain('Figure X with a stepped line');
  expect(html).toContain('Answer figure 4');
  expect(html).toContain('Figure X');
  expect(html).toContain('(4)');
  expect(html).not.toContain('<img');
});
