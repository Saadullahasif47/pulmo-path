import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { PlannerScreen } from '../src/features/planner/PlannerScreen';
import { useResearchAccess } from '../src/features/research/access';
import { useLungHealth } from '../src/features/summary/useLungHealth';

export default function Planner() {
  const router = useRouter();
  const { status, signOut } = useSession();
  const { lungCheck } = useResearchAccess();
  const { health } = useLungHealth(lungCheck);
  if (status === 'signed_out') return <Redirect href="/" />;
  return (
    <PlannerScreen
      onEmergency={() => router.push('/emergency')}
      onSignOut={() => void signOut().then(() => router.replace('/'))}
      air={health && health.level !== 'unknown' ? health.air : null}
    />
  );
}
