import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useState } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { colors } from '../src/design-system/tokens';
import { defaultSession, SessionProvider } from '../src/features/auth/SessionProvider';
import { OnboardingProvider } from '../src/features/onboarding/OnboardingProvider';
import { I18nProvider } from '../src/i18n/I18nProvider';
import { secureKeyValueStore } from '../src/storage/secureKeyValueStore';

// Routes and navigation only (Master Plan Section 9); screens live in src/features.
export default function RootLayout() {
  const [session] = useState(defaultSession);
  return (
    <SafeAreaProvider>
      <I18nProvider store={secureKeyValueStore}>
        <SessionProvider session={session}>
          <OnboardingProvider>
            <StatusBar style="dark" />
            <Stack
              screenOptions={{
                headerShown: false,
                animation: 'slide_from_right',
                contentStyle: { backgroundColor: colors.background },
              }}
            />
          </OnboardingProvider>
        </SessionProvider>
      </I18nProvider>
    </SafeAreaProvider>
  );
}
