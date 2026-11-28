import { Stack } from 'expo-router';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { OnboardingProvider } from '../src/features/onboarding/OnboardingProvider';
import { I18nProvider } from '../src/i18n/I18nProvider';

// Routes and navigation only (Master Plan Section 9); screens live in src/features.
export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <I18nProvider>
        <OnboardingProvider>
          <Stack screenOptions={{ headerShown: false }} />
        </OnboardingProvider>
      </I18nProvider>
    </SafeAreaProvider>
  );
}
