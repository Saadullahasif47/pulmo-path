import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { LungProfileScreen } from '../src/features/lungprofile/LungProfileScreen';
import { useResearchAccess } from '../src/features/research/access';

export default function Profile() {
  const router = useRouter();
  const { status } = useSession();
  const { lungCheck } = useResearchAccess();
  if (status === 'signed_out') return <Redirect href="/" />;
  return (
    <LungProfileScreen
      onEmergency={() => router.push('/emergency')}
      onAddXray={lungCheck ? () => router.push('/lung-check') : undefined}
      onMyXrays={lungCheck ? () => router.push('/my-xrays') : undefined}
    />
  );
}
