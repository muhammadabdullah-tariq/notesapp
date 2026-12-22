export const CATEGORIES = ['Study', 'Work', 'Personal', 'Other'];

export const noteCount = (n) => `${n} ${n === 1 ? 'note' : 'notes'}`;

export const shortDate = (value) =>
  new Date(value).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
