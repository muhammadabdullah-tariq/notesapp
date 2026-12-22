import { expect, test } from 'vitest';
import { noteCount, shortDate } from './format.js';

test('noteCount uses the right plural', () => {
  expect(noteCount(0)).toBe('0 notes');
  expect(noteCount(1)).toBe('1 note');
  expect(noteCount(2)).toBe('2 notes');
});

test('shortDate shows day, month and year', () => {
  expect(shortDate('2026-12-23T12:00:00Z')).toBe('23 Dec 2026');
});
