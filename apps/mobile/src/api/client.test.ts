import { describe, expect, it } from '@jest/globals';

import { health, ready } from './generated';

// The generated client is committed and regenerated in CI from contracts/openapi/openapi.v1.json.
describe('generated API client', () => {
  it('has one function per /api/v1 operation, named by operationId', () => {
    expect(typeof health).toBe('function');
    expect(typeof ready).toBe('function');
  });
});
