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

/** Asks the server only in a sandbox build; a store build never even asks. */
export function useResearchAccess(sandboxBuild: boolean = isSandboxBuild()): ResearchAccess {
  const [access, setAccess] = useState<ResearchAccess>(NO_RESEARCH);
  useEffect(() => {
    if (!sandboxBuild) return;
    let active = true;
    void call(() => features()).then((result) => {
      if (active) setAccess(researchAccess(true, result.ok ? result.data : null));
    });
    return () => {
      active = false;
    };
  }, [sandboxBuild]);
  return access;
}
