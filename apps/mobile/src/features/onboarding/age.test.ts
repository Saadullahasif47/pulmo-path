import { describe, expect, it } from '@jest/globals';

import { type AgeDecision, checkAge } from './age';

// The same table as the API's test_age_rule.py (S23).
const CASES: [string, boolean, AgeDecision][] = [
  ['1990', false, 'adult'],
  ['2007', false, 'adult'],
  ['2008', false, 'confirmation_needed'],
  ['2008', true, 'adult'],
  ['2009', true, 'under_18'],
  ['2026', false, 'under_18'],
  ['2027', false, 'invalid_year'],
  ['1899', false, 'invalid_year'],
  ['19a0', false, 'invalid_year'],
  ['', false, 'invalid_year'],
  [' 1990 ', false, 'adult'],
];

describe('checkAge', () => {
  it.each(CASES)('%s (confirms %s) -> %s', (year, confirms, decision) => {
    expect(checkAge(year, confirms, 2026)).toBe(decision);
  });
});
