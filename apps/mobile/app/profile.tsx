import { Redirect, useFocusEffect, useRouter } from 'expo-router';
import { useCallback } from 'react';

import { useSession } from '../src/features/auth/SessionProvider';
import { LungProfileScreen } from '../src/features/lungprofile/LungProfileScreen';
import { useResearchAccess } from '../src/features/research/access';
import { useLungHealth } from '../src/features/summary/useLungHealth';

export default function Profile() {
  const router = useRouter();
  const { status } = useSession();
  const { lungCheck } = useResearchAccess();
  const { health, input, reload } = useLungHealth(lungCheck);
  // Coming back from Lung Check or a check-in shows the new summary straight away.
  useFocusEffect(useCallback(() => reload(), [reload]));
  if (status === 'signed_out') return <Redirect href="/" />;
  return (
    <LungProfileScreen
      onEmergency={() => router.push('/emergency')}
      onAddXray={lungCheck ? () => router.push('/lung-check') : undefined}
      onMyXrays={lungCheck ? () => router.push('/my-xrays') : undefined}
      health={health}
      respiratory={input?.respiratory ?? null}
      latestXray={input?.xray ?? null}
      onChanged={reload}
    />
  );
}
