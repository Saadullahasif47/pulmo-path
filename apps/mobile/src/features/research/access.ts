import { useEffect, useState } from 'react';

import { isSandboxBuild } from '../../api/config';
import { call } from '../../api/errors';
import { type Features, features } from '../../api/generated';

export type ResearchAccess = { researchLab: boolean; lungCheck: boolean };

export const NO_RESEARCH: ResearchAccess = { researchLab: false, lungCheck: false };

/**
 * Track B screens need BOTH a sandbox build and a sandbox server that enables them (ADR-002,
 * S48, S58). Anything missing or unknown means no access.
 */
export function researchAccess(sandboxBuild: boolean, server: Features | null): ResearchAccess {
  if (!sandboxBuild || server === null || !server.sandbox || !server.research_lab) {
    return NO_RESEARCH;
  }
  return { researchLab: true, lungCheck: server.lung_check };
}

// The last answer, so the next screen opens straight away instead of asking again.
let remembered: ResearchAccess | null = null;

/** Forget the remembered answer (tests, and after the server address changes). */
export function forgetResearchAccess(): void {
  remembered = null;
}

/**
 * Asks the server only in a sandbox build; a store build never even asks. `checked` stays false
 * until the answer arrives, so a screen can wait instead of sending the person away (it used to
 * treat "not asked yet" as "no access" and bounce back to Home).
 */
export function useResearchAccess(
  sandboxBuild: boolean = isSandboxBuild(),
): ResearchAccess & { checked: boolean } {
  const [access, setAccess] = useState<ResearchAccess | null>(() =>
    sandboxBuild ? remembered : NO_RESEARCH,
  );
  useEffect(() => {
    if (!sandboxBuild) return;
    let active = true;
    void call(() => features()).then((result) => {
      const found = researchAccess(true, result.ok ? result.data : null);
      if (result.ok) remembered = found;
      if (active) setAccess(found);
    });
    return () => {
      active = false;
    };
  }, [sandboxBuild]);
  return { ...(access ?? NO_RESEARCH), checked: access !== null };
}
