import { createContext, type ReactNode, useContext, useMemo, useState } from 'react';

// What onboarding collects before sign-up, held in memory only until the account is created.
export type AdultConfirmation = { birthYear: number; confirmsAdult: boolean };

type Onboarding = {
  adult: AdultConfirmation | null;
  setAdult: (adult: AdultConfirmation | null) => void;
};

const OnboardingContext = createContext<Onboarding | null>(null);

export function OnboardingProvider({ children }: { children: ReactNode }) {
  const [adult, setAdult] = useState<AdultConfirmation | null>(null);
  const value = useMemo(() => ({ adult, setAdult }), [adult]);
  return <OnboardingContext.Provider value={value}>{children}</OnboardingContext.Provider>;
}

export function useOnboarding(): Onboarding {
  const value = useContext(OnboardingContext);
  if (value === null) throw new Error('useOnboarding must be used inside OnboardingProvider');
  return value;
}
