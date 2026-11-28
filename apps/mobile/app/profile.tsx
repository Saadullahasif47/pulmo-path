import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { LungProfileScreen } from '../src/features/lungprofile/LungProfileScreen';

export default function Profile() {
  const router = useRouter();
  const { status } = useSession();
  if (status === 'signed_out') return <Redirect href="/" />;
  return <LungProfileScreen onEmergency={() => router.push('/emergency')} />;
}
