import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { LungCheckScreen } from '../src/features/lungcheck/LungCheckScreen';
import { useResearchAccess } from '../src/features/research/access';

// Sandbox build and sandbox server with the TB feature on, or nothing (S48, S58).
export default function LungCheck() {
  const router = useRouter();
  const { status } = useSession();
  const { lungCheck } = useResearchAccess();
  if (status === 'signed_out') return <Redirect href="/" />;
  if (!lungCheck) return <Redirect href="/home" />;
  return (
    <LungCheckScreen
      onEmergency={() => router.push('/emergency')}
      onOpenMyXrays={() => router.push('/my-xrays')}
    />
  );
}
