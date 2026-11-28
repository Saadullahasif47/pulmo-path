import { useRouter } from 'expo-router';
import { useCallback } from 'react';

import { ConsentScreen } from '../src/features/consent/ConsentScreen';

export default function Consent() {
  const router = useRouter();
  const onDone = useCallback(() => router.replace('/home'), [router]);
  return <ConsentScreen onDone={onDone} onEmergency={() => router.push('/emergency')} />;
}
