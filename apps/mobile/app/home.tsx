import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { HomeScreen } from '../src/features/home/HomeScreen';

const ROUTES = { planner: '/planner', profile: '/profile', peakFlow: '/peak-flow' } as const;

export default function Home() {
  const router = useRouter();
  const { status, signOut } = useSession();
  if (status === 'signed_out') return <Redirect href="/" />;
  return (
    <HomeScreen
      onOpen={(target) => router.push(ROUTES[target])}
      onEmergency={() => router.push('/emergency')}
      onSignOut={() => void signOut().then(() => router.replace('/'))}
    />
  );
}
