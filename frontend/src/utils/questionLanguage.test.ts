import { describe, expect, it } from 'vitest';
import { questionLanguageText, splitQuestionLanguages } from './questionLanguage';

describe('question language display', () => {
  it('switches English and Hindi while retaining names in the translation', () => {
    const text = 'What is PLANT? PLANT का अर्थ क्या है?';
    expect(questionLanguageText(text, 'first')).toBe('What is PLANT?');
    expect(questionLanguageText(text, 'second')).toBe('PLANT का अर्थ क्या है?');
    expect(questionLanguageText(text, 'both')).toBe(text);
  });
  it('switches a Tamil translation on a separate line', () => {
    expect(splitQuestionLanguages('Choose a number.\nஎண்ணைத் தேர்ந்தெடுக்கவும்.'))
      .toEqual(['Choose a number.', 'எண்ணைத் தேர்ந்தெடுக்கவும்.']);
  });
  it('keeps shared numeric answers and single-language text', () => {
    expect(questionLanguageText('42', 'second')).toBe('42');
    expect(questionLanguageText('English only', 'second')).toBe('English only');
  });
  it('keeps a parenthesized answer translation together', () => {
    expect(splitQuestionLanguages('Only A follows (केवल A सही है)'))
      .toEqual(['Only A follows', '(केवल A सही है)']);
  });
});
