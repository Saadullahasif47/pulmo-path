import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { HomeScreen } from '../src/features/home/HomeScreen';
import { useResearchAccess } from '../src/features/research/access';

const ROUTES = {
  planner: '/planner',
  profile: '/profile',
  healthCheck: '/health-check',
  peakFlow: '/peak-flow',
  researchLab: '/research',
} as const;

export default function Home() {
  const router = useRouter();
  const { status, signOut } = useSession();
  const { researchLab } = useResearchAccess();
  if (status === 'signed_out') return <Redirect href="/" />;
  return (
    <HomeScreen
      researchLab={researchLab}
      onOpen={(target) => router.push(ROUTES[target])}
      onEmergency={() => router.push('/emergency')}
      onSignOut={() => void signOut().then(() => router.replace('/'))}
    />
  );
}
