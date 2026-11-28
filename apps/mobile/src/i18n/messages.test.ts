import { describe, expect, it } from '@jest/globals';

import { isRtl, LOCALES, MESSAGES, TRANSLATION_STATUS } from './messages';

describe('messages', () => {
  const keys = Object.keys(MESSAGES['en-PK']).sort();

  it.each(LOCALES)('%s has every key, each with text', (locale) => {
    const messages = MESSAGES[locale];
    expect(Object.keys(messages).sort()).toEqual(keys);
    for (const text of Object.values(messages)) {
      expect(text.trim().length).toBeGreaterThan(0);
    }
  });

  it('marks the Urdu texts as drafts until they are reviewed', () => {
    expect(TRANSLATION_STATUS['en-PK']).toBe('source');
    expect(TRANSLATION_STATUS['ur-PK']).toBe('draft_pending_review');
    expect(TRANSLATION_STATUS['ur-Latn-PK']).toBe('draft_pending_review');
  });

  it('writes only Urdu script right to left', () => {
    expect(LOCALES.filter(isRtl)).toEqual(['ur-PK']);
  });

  it('never calls anything "safe" (Claims Policy)', () => {
    for (const locale of LOCALES) {
      for (const text of Object.values(MESSAGES[locale])) {
        expect(text.toLowerCase()).not.toMatch(/\bsafe\b/);
      }
    }
  });
});
