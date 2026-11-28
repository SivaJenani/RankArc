import { beforeEach, expect, test, vi } from 'vitest';
vi.mock('../api/demo', () => ({ DEMO_MODE: false }));
import { TEST_STORAGE_KEY, useTestStore } from './testStore';

beforeEach(() => {
  const values = new Map<string, string>();
  vi.stubGlobal('sessionStorage', {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
  });
  useTestStore.getState().resetTest();
  useTestStore.getState().initTest(1, [{ id: 1, number: 1, text: 'Question', options: [], correct_option_id: null }], 60);
});

test('pause preserves answers and time and is saved for refresh', () => {
  const actions = useTestStore.getState();
  actions.setAnswer(1, 10);
  actions.tickTimer();
  actions.setPaused(true);
  actions.tickTimer();
  actions.setAnswer(1, 20);
  expect(useTestStore.getState().timeLeft).toBe(59);
  expect(useTestStore.getState().answers[1]).toBe(10);
  expect(JSON.parse(sessionStorage.getItem(TEST_STORAGE_KEY)!)).toMatchObject({ isPaused: true, timeLeft: 59, answers: { 1: 10 } });
  actions.setPaused(false);
  actions.tickTimer();
  expect(useTestStore.getState().timeLeft).toBe(58);
});

test('new attempts and reset clear pause state', () => {
  const actions = useTestStore.getState();
  actions.setPaused(true);
  actions.initTest(2, [], 120);
  expect(useTestStore.getState().isPaused).toBe(false);
  actions.resetTest();
  expect(sessionStorage.getItem(TEST_STORAGE_KEY)).toBeNull();
});

test('pending submission freezes answers and timer', () => {
  const actions = useTestStore.getState();
  actions.setSubmitting(true);
  actions.tickTimer();
  actions.setAnswer(1, 10);
  expect(useTestStore.getState().timeLeft).toBe(60);
  expect(useTestStore.getState().answers[1]).toBeNull();
});

test('save and next requires an answer, while skip records an unanswered question', () => {
  const actions = useTestStore.getState();
  const question = actions.questions[0];
  actions.initTest(2, [question, { ...question, id: 2, number: 2 }], 60);
  actions.saveAndNext();
  expect(useTestStore.getState().currentIndex).toBe(0);
  actions.skipQuestion();
  expect(useTestStore.getState().currentIndex).toBe(1);
  expect(useTestStore.getState().skipped[1]).toBe(true);
  expect(useTestStore.getState().answers[1]).toBeNull();
  expect(JSON.parse(sessionStorage.getItem(TEST_STORAGE_KEY)!)).toMatchObject({ skipped: { 1: true } });
  actions.setCurrentIndex(0);
  actions.setAnswer(1, 10);
  expect(useTestStore.getState().skipped[1]).toBe(false);
  actions.skipQuestion();
  expect(useTestStore.getState().currentIndex).toBe(0);
  expect(useTestStore.getState().answers[1]).toBe(10);
  actions.saveAndNext();
  expect(useTestStore.getState().currentIndex).toBe(1);
});

test('skipping the last question stays within bounds and new attempts reset skipped flags', () => {
  const actions = useTestStore.getState();
  actions.skipQuestion();
  expect(useTestStore.getState().currentIndex).toBe(0);
  expect(useTestStore.getState().skipped[1]).toBe(true);
  actions.initTest(2, actions.questions, 60);
  expect(useTestStore.getState().skipped).toEqual({});
});

test('navigation actions cannot advance a paused test', () => {
  const actions = useTestStore.getState();
  actions.setPaused(true);
  actions.skipQuestion();
  expect(useTestStore.getState().skipped).toEqual({});
  actions.saveAndNext();
  expect(useTestStore.getState().currentIndex).toBe(0);
});
