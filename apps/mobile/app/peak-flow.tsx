import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { PeakFlowScreen } from '../src/features/companion/PeakFlowScreen';

export default function PeakFlow() {
  const router = useRouter();
  const { status } = useSession();
  if (status === 'signed_out') return <Redirect href="/" />;
  return <PeakFlowScreen onEmergency={() => router.push('/emergency')} />;
}
