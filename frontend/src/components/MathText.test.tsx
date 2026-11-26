import { expect, test } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import MathText from './MathText';

test('renders explicit positive, negative and symbolic exponents', () => {
  expect(renderToStaticMarkup(<MathText text="x^2 + 10^{-3} + y^(n+1)" />))
    .toBe('x<sup>2</sup> + 10<sup>-3</sup> + y<sup>n+1</sup>');
});

test('preserves existing superscripts and ambiguous trailing digits', () => {
  expect(renderToStaticMarkup(<MathText text="x² + cm³, CO2, x2, 2026" />))
    .toBe('x² + cm³, CO2, x2, 2026');
});

test('shows square centimetres explicitly for flattened and formatted area units', () => {
  for (const unit of ['cm 2', 'cm2', 'cm²', 'cm^2', 'cm^{2}']) {
    expect(renderToStaticMarkup(<MathText text={`661.5√3 ${unit}`} />)).toBe('661.5√3 sq. cm');
  }
  expect(renderToStaticMarkup(<MathText text="21 cm radius; x2; cm 20; cm³" />))
    .toBe('21 cm radius; x2; cm 20; cm³');
});

test('preserves symbols, language scripts, literal markup and subscripts', () => {
  const symbols = '− × ÷ ± ≠ ≤ ≥ √ ∞ π θ α β ₹ ° ∈ ∪ ∩ ½ H₂O தமிழ் हिंदी';
  expect(renderToStaticMarkup(<MathText text={symbols} />)).toBe(symbols);
  expect(renderToStaticMarkup(<MathText text="H_{2}O + x^{n+1}" />))
    .toBe('H<sub>2</sub>O + x<sup>n+1</sup>');
  expect(renderToStaticMarkup(<MathText text={'a < b & <script>alert(1)</script>'} />))
    .toBe('a &lt; b &amp; &lt;script&gt;alert(1)&lt;/script&gt;');
  expect(renderToStaticMarkup(<MathText text="question_id" />)).toBe('question_id');
});
