import { Redirect, useRouter } from 'expo-router';

import { WaitingScreen } from '../src/design-system/components';
import { useSession } from '../src/features/auth/SessionProvider';
import { MyXraysScreen } from '../src/features/lungcheck/MyXraysScreen';
import { useResearchAccess } from '../src/features/research/access';

// Sandbox build and sandbox server with the TB feature on, or nothing (S48, S58).
export default function MyXrays() {
  const router = useRouter();
  const { status } = useSession();
  const { lungCheck, checked } = useResearchAccess();
  if (status === 'signed_out') return <Redirect href="/" />;
  if (!checked) return <WaitingScreen />;
  if (!lungCheck) return <Redirect href="/home" />;
  return (
    <MyXraysScreen
      onEmergency={() => router.push('/emergency')}
      onAddXray={() => router.push('/lung-check')}
    />
  );
}
