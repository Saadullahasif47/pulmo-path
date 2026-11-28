import { useRouter } from 'expo-router';

import { SignInScreen } from '../src/features/auth/SignInScreen';

export default function SignIn() {
  const router = useRouter();
  return (
    <SignInScreen
      onSignedIn={() => router.replace('/consent')}
      onNeedsAge={() => router.replace('/age')}
      onEmergency={() => router.push('/emergency')}
    />
  );
}
