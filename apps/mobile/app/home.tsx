import { Redirect, useFocusEffect, useRouter } from 'expo-router';
import { useCallback } from 'react';

import { useSession } from '../src/features/auth/SessionProvider';
import { HomeScreen } from '../src/features/home/HomeScreen';
import { useResearchAccess } from '../src/features/research/access';
import { useLungHealth } from '../src/features/summary/useLungHealth';

const ROUTES = {
  planner: '/planner',
  profile: '/profile',
  healthCheck: '/health-check',
  peakFlow: '/peak-flow',
  researchLab: '/research',
  myXrays: '/my-xrays',
} as const;

export default function Home() {
  const router = useRouter();
  const { status, signOut } = useSession();
  const { researchLab, lungCheck } = useResearchAccess();
  const { health, reload } = useLungHealth(lungCheck);
  // Coming back from a check-in or the profile shows the new summary straight away.
  useFocusEffect(useCallback(() => reload(), [reload]));
  if (status === 'signed_out') return <Redirect href="/" />;
  return (
    <HomeScreen
      researchLab={researchLab}
      lungCheck={lungCheck}
      health={health}
      onOpen={(target) => router.push(ROUTES[target])}
      onEmergency={() => router.push('/emergency')}
      onSignOut={() => void signOut().then(() => router.replace('/'))}
    />
  );
}
