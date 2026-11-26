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
