import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { WelcomeScreen } from '../src/features/onboarding/WelcomeScreen';

export default function Welcome() {
  const router = useRouter();
  const { status } = useSession();
  if (status === 'signed_in') return <Redirect href="/consent" />;
  return (
    <WelcomeScreen
      onStart={() => router.push('/age')}
      onHaveAccount={() => router.push('/sign-in?tab=signin')}
      onEmergency={() => router.push('/emergency')}
    />
  );
}
