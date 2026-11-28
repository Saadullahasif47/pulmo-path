import { Redirect, useRouter } from 'expo-router';

import { useSession } from '../src/features/auth/SessionProvider';
import { useResearchAccess } from '../src/features/research/access';
import { ResearchLabScreen } from '../src/features/research/ResearchLabScreen';

export default function Research() {
  const router = useRouter();
  const { status } = useSession();
  const { researchLab, lungCheck } = useResearchAccess();
  if (status === 'signed_out') return <Redirect href="/" />;
  if (!researchLab) return <Redirect href="/home" />;
  return (
    <ResearchLabScreen
      lungCheckAvailable={lungCheck}
      onOpenLungCheck={() => router.push('/lung-check')}
      onEmergency={() => router.push('/emergency')}
    />
  );
}
