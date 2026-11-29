import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { HealthCheckScreen } from '../src/features/companion/HealthCheckScreen';

export default function HealthCheck() {
  const router = useRouter();
  const { status } = useSession();
  if (status === 'signed_out') return <Redirect href="/" />;
  return <HealthCheckScreen onEmergency={() => router.push('/emergency')} />;
}
