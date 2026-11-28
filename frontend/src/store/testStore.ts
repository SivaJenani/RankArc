import { create } from 'zustand';
import { DEMO_MODE } from '../api/demo';
export const TEST_STORAGE_KEY = DEMO_MODE ? 'rankly_demo_test' : 'rankly_test';
import type { Question } from '../types';

interface TestState {
  questions: Question[];
  answers: Record<number, number | null>; // questionId -> selectedOptionId
  timeSpent: Record<number, number>; // questionId -> seconds
  currentIndex: number;
  timeLeft: number; // seconds remaining
  attemptId: number | null;
  isSubmitting: boolean;
  isPaused: boolean;
  skipped: Record<number, boolean>;
}

interface TestActions {
  initTest: (attemptId: number, questions: Question[], durationSeconds: number) => void;
  setAnswer: (questionId: number, optionId: number | null) => void;
  setCurrentIndex: (index: number) => void;
  tickTimer: () => void;
  addTimeSpent: (questionId: number, seconds: number) => void;
  setSubmitting: (val: boolean) => void;
  setPaused: (val: boolean) => void;
  saveAndNext: () => void;
  skipQuestion: () => void;
  resetTest: () => void;
}

const initialState: TestState = {
  questions: [],
  answers: {},
  timeSpent: {},
  currentIndex: 0,
  timeLeft: 0,
  attemptId: null,
  isSubmitting: false,
  isPaused: false,
  skipped: {},
};

export const useTestStore = create<TestState & TestActions>((set) => ({
  ...initialState,

  initTest: (attemptId, questions, durationSeconds) => {
    const answers: Record<number, number | null> = {};
    questions.forEach((q) => {
      answers[q.id] = null;
    });
    const state = { attemptId, questions, answers, timeSpent: {}, skipped: {}, currentIndex: 0, timeLeft: durationSeconds, isSubmitting: false, isPaused: false };
    set(state);
    // Persist to sessionStorage for refresh resilience
    sessionStorage.setItem(TEST_STORAGE_KEY, JSON.stringify(state));
  },

  setAnswer: (questionId, optionId) =>
    set((state) => {
      if (state.isPaused || state.isSubmitting) return state;
      const updated = { ...state.answers, [questionId]: optionId };
      return { answers: updated, skipped: { ...state.skipped, [questionId]: false } };
    }),

  setCurrentIndex: (index) => set({ currentIndex: index }),

  saveAndNext: () => set((state) => {
    const question = state.questions[state.currentIndex];
    if (state.isPaused || state.isSubmitting || !question || state.answers[question.id] == null) return state;
    return { currentIndex: Math.min(state.questions.length - 1, state.currentIndex + 1) };
  }),

  skipQuestion: () => set((state) => {
    const question = state.questions[state.currentIndex];
    if (state.isPaused || state.isSubmitting || !question || state.answers[question.id] != null) return state;
    return {
      skipped: { ...state.skipped, [question.id]: true },
      currentIndex: Math.min(state.questions.length - 1, state.currentIndex + 1),
    };
  }),

  tickTimer: () =>
    set((state) => {
      if (state.isPaused || state.isSubmitting) return state;
      const newTime = Math.max(0, state.timeLeft - 1);
      return { timeLeft: newTime };
    }),

  addTimeSpent: (questionId, seconds) =>
    set((state) => ({
      timeSpent: {
        ...state.timeSpent,
        [questionId]: (state.timeSpent[questionId] || 0) + seconds,
      },
    })),

  setSubmitting: (val) => set({ isSubmitting: val }),
  setPaused: (val) => set({ isPaused: val }),

  resetTest: () => {
    sessionStorage.removeItem(TEST_STORAGE_KEY);
    set(initialState);
  },
}));

// Persist both real and sample progress, under separate keys.
useTestStore.subscribe(state => {
  if (state.attemptId === null) sessionStorage.removeItem(TEST_STORAGE_KEY);
  else sessionStorage.setItem(TEST_STORAGE_KEY, JSON.stringify(state));
});
