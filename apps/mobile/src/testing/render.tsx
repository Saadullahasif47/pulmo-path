import { render } from '@testing-library/react-native';
import type { ReactElement } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { OnboardingProvider } from '../features/onboarding/OnboardingProvider';
import { I18nProvider } from '../i18n/I18nProvider';
import type { Locale } from '../i18n/messages';

const METRICS = {
  frame: { x: 0, y: 0, width: 390, height: 844 },
  insets: { top: 0, left: 0, right: 0, bottom: 0 },
};

/** Render a screen inside the app's providers, in a fixed language. */
export function renderScreen(ui: ReactElement, locale: Locale = 'en-PK') {
  return render(
    <SafeAreaProvider initialMetrics={METRICS}>
      <I18nProvider initialLocale={locale}>
        <OnboardingProvider>{ui}</OnboardingProvider>
      </I18nProvider>
    </SafeAreaProvider>,
  );
}
