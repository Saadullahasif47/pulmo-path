import { useRouter } from 'expo-router';

import { AgeCheckScreen } from '../src/features/onboarding/AgeCheckScreen';

export default function Age() {
  const router = useRouter();
  return (
    <AgeCheckScreen
      onAdult={() => router.push('/sign-in?tab=signup')}
      onEmergency={() => router.push('/emergency')}
    />
  );
}
