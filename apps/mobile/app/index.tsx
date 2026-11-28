import { useRouter } from 'expo-router';

import { WelcomeScreen } from '../src/features/onboarding/WelcomeScreen';

export default function Welcome() {
  const router = useRouter();
  return (
    <WelcomeScreen
      onStart={() => router.push('/age')}
      onEmergency={() => router.push('/emergency')}
    />
  );
}
