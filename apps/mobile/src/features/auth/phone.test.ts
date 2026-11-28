import { describe, expect, it } from '@jest/globals';

import { toE164Pakistan } from './phone';

describe('toE164Pakistan', () => {
  it.each([
    '03001234567',
    '0300 1234567',
    '0300-1234567',
    '3001234567',
    '+92 300 1234567',
    '+923001234567',
    '00923001234567',
    '923001234567',
  ])('%s -> +923001234567', (input) => {
    expect(toE164Pakistan(input)).toBe('+923001234567');
  });

  it.each(['', '0421234567', '0300123456', '030012345678', '+443001234567', 'abc'])(
    'refuses %s',
    (input) => {
      expect(toE164Pakistan(input)).toBeNull();
    },
  );
});
