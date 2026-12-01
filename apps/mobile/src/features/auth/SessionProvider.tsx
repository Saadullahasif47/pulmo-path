import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';

import { configureApi } from '../../api/config';
import { call } from '../../api/errors';
import { refresh, signOut as signOutApi } from '../../api/generated';
import { restoreServerAddress } from '../../api/serverAddress';
import { secureKeyValueStore } from '../../storage/secureKeyValueStore';
import { secureTokenStore } from '../../storage/secureTokenStore';
import { Session, type TokenPair } from './session';

export type SessionStatus = 'loading' | 'signed_out' | 'signed_in';

type SessionState = {
  status: SessionStatus;
  signedIn: (tokens: TokenPair) => Promise<void>;
  signOut: () => Promise<void>;
};

const SessionContext = createContext<SessionState | null>(null);

export function defaultSession(): Session {
  return new Session(secureTokenStore, (refreshToken) =>
    call(() => refresh({ body: { refresh_token: refreshToken } })),
  );
}

export function SessionProvider({ children, session }: { children: ReactNode; session: Session }) {
  const [status, setStatus] = useState<SessionStatus>('loading');

  useEffect(() => {
    configureApi(() => session.accessToken());
    let active = true;
    // A demo build first goes back to the server typed in on this phone, then restores the session.
    void restoreServerAddress(secureKeyValueStore)
      .then(() => session.restore())
      .then((restored) => {
        if (active) setStatus(restored ? 'signed_in' : 'signed_out');
      });
    return () => {
      active = false;
    };
  }, [session]);

  const signedIn = useCallback(
    async (tokens: TokenPair) => {
      await session.accept(tokens);
      setStatus('signed_in');
    },
    [session],
  );

  const signOut = useCallback(async () => {
    await call(() => signOutApi()); // best effort: the device forgets the session either way
    await session.clear();
    setStatus('signed_out');
  }, [session]);

  const value = useMemo(() => ({ status, signedIn, signOut }), [status, signedIn, signOut]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionState {
  const value = useContext(SessionContext);
  if (value === null) throw new Error('useSession must be used inside SessionProvider');
  return value;
}
