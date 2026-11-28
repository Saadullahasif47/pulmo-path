import { Stack } from 'expo-router';
import { useState } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { defaultSession, SessionProvider } from '../src/features/auth/SessionProvider';
import { OnboardingProvider } from '../src/features/onboarding/OnboardingProvider';
import { I18nProvider } from '../src/i18n/I18nProvider';

// Routes and navigation only (Master Plan Section 9); screens live in src/features.
export default function RootLayout() {
  const [session] = useState(defaultSession);
  return (
    <SafeAreaProvider>
      <I18nProvider>
        <SessionProvider session={session}>
          <OnboardingProvider>
            <Stack screenOptions={{ headerShown: false }} />
          </OnboardingProvider>
        </SessionProvider>
      </I18nProvider>
    </SafeAreaProvider>
  );
}
