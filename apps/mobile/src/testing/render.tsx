import { render } from '@testing-library/react-native';
import type { ReactElement } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Session, type TokenStore } from '../features/auth/session';
import { SessionProvider } from '../features/auth/SessionProvider';
import { OnboardingProvider } from '../features/onboarding/OnboardingProvider';
import { I18nProvider } from '../i18n/I18nProvider';
import type { Locale } from '../i18n/messages';

const METRICS = {
  frame: { x: 0, y: 0, width: 390, height: 844 },
  insets: { top: 0, left: 0, right: 0, bottom: 0 },
};

/** An in-memory token store standing in for SecureStore. */
export function memoryStore(initial: string | null = null): TokenStore & { value: string | null } {
  const store = {
    value: initial,
    read: async () => store.value,
    write: async (token: string) => {
      store.value = token;
    },
    remove: async () => {
      store.value = null;
    },
  };
  return store;
}

/** A signed-out session that never reaches the network. */
export function testSession(): Session {
  return new Session(memoryStore(), async () => ({ ok: false, code: 'invalid_token' }));
}

/** Render a screen inside the app's providers, in a fixed language. */
export function renderScreen(
  ui: ReactElement,
  locale: Locale = 'en-PK',
  session: Session = testSession(),
) {
  return render(
    <SafeAreaProvider initialMetrics={METRICS}>
      <I18nProvider initialLocale={locale}>
        <SessionProvider session={session}>
          <OnboardingProvider>{ui}</OnboardingProvider>
        </SessionProvider>
      </I18nProvider>
    </SafeAreaProvider>,
  );
}
