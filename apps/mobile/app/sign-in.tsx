import { useLocalSearchParams, useRouter } from 'expo-router';

import { SignInScreen } from '../src/features/auth/SignInScreen';

export default function SignIn() {
  const router = useRouter();
  const { tab } = useLocalSearchParams<{ tab?: string }>();
  return (
    <SignInScreen
      initialTab={tab === 'signup' ? 'signup' : 'signin'}
      onSignedIn={() => router.replace('/consent')}
      onNeedsAge={() => router.replace('/age')}
      onEmergency={() => router.push('/emergency')}
    />
  );
}
