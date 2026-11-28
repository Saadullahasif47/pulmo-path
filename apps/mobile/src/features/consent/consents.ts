// Which consent documents still need the person's decision (Section 7: separate, versioned
// consents). App terms are required; research and session location are optional. X-ray
// processing is asked only when Lung Check is opened (sandbox, later).

import type { ConsentDocument, ConsentRecord } from '../../api/generated';

export const ASKED_AT_START = ['app_terms', 'research', 'session_location'] as const;
export type StartConsent = (typeof ASKED_AT_START)[number];
export const REQUIRED: StartConsent = 'app_terms';

export type AskedDocument = ConsentDocument & { consent_type: StartConsent };

function isAskedAtStart(document: ConsentDocument): document is AskedDocument {
  return (ASKED_AT_START as readonly string[]).includes(document.consent_type);
}

/** Documents of the start set with no decision yet for their current version, in a fixed order. */
export function pendingDocuments(
  documents: ConsentDocument[],
  records: ConsentRecord[],
): AskedDocument[] {
  const decided = new Set(
    records
      .filter((r) => r.withdrawn_at === null)
      .map((r) => `${r.consent_type}@${r.document_version}`),
  );
  return documents
    .filter(isAskedAtStart)
    .filter((d) => !decided.has(`${d.consent_type}@${d.version}`))
    .sort(
      (a, b) => ASKED_AT_START.indexOf(a.consent_type) - ASKED_AT_START.indexOf(b.consent_type),
    );
}

/** True when the current app terms are granted and not withdrawn. */
export function termsAccepted(documents: ConsentDocument[], records: ConsentRecord[]): boolean {
  const terms = documents.find((d) => d.consent_type === REQUIRED);
  if (terms === undefined) return false;
  return records.some(
    (r) =>
      r.consent_type === REQUIRED &&
      r.document_version === terms.version &&
      r.granted &&
      r.withdrawn_at === null,
  );
}
