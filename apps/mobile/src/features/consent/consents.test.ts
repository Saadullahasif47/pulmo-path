import { describe, expect, it } from '@jest/globals';

import type { ConsentDocument, ConsentRecord } from '../../api/generated';
import { pendingDocuments, termsAccepted } from './consents';

const doc = (consent_type: ConsentDocument['consent_type'], version = 'v1'): ConsentDocument => ({
  consent_type,
  version,
  language: 'en-PK',
  title: `${consent_type} title`,
  body: 'Fixture text (not a real consent).',
  body_sha256: 'x',
  published_at: '2026-11-28T00:00:00Z',
});

const record = (
  consent_type: ConsentRecord['consent_type'],
  granted: boolean,
  version = 'v1',
  withdrawn = false,
): ConsentRecord => ({
  id: `${consent_type}-${version}`,
  consent_type,
  document_version: version,
  granted,
  granted_at: '2026-11-28T00:00:00Z',
  withdrawn_at: withdrawn ? '2026-11-28T01:00:00Z' : null,
});

const DOCS = [doc('research'), doc('xray_processing'), doc('session_location'), doc('app_terms')];

describe('consents at the start', () => {
  it('asks the terms first, then the optional ones, never X-ray processing', () => {
    expect(pendingDocuments(DOCS, []).map((d) => d.consent_type)).toEqual([
      'app_terms',
      'research',
      'session_location',
    ]);
  });

  it('skips decided versions but asks again for a new version or after a withdrawal', () => {
    const records = [record('app_terms', true), record('research', false, 'v1', true)];
    const docs = [doc('app_terms'), doc('research'), doc('session_location', 'v2')];

    expect(pendingDocuments(docs, records).map((d) => d.consent_type)).toEqual([
      'research',
      'session_location',
    ]);
  });

  it('accepts only the current, granted, not withdrawn terms', () => {
    expect(termsAccepted(DOCS, [record('app_terms', true)])).toBe(true);
    expect(termsAccepted(DOCS, [record('app_terms', false)])).toBe(false);
    expect(termsAccepted(DOCS, [record('app_terms', true, 'v1', true)])).toBe(false);
    expect(termsAccepted([doc('app_terms', 'v2')], [record('app_terms', true)])).toBe(false);
    expect(termsAccepted([], [record('app_terms', true)])).toBe(false);
  });
});
