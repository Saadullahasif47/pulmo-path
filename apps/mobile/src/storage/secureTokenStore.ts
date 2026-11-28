import * as SecureStore from 'expo-secure-store';

import type { TokenStore } from '../features/auth/session';

const KEY = 'lungguard.refresh_token';

// Keychain / Keystore; never AsyncStorage or logs (Section 11). Not synced to other devices.
const OPTIONS: SecureStore.SecureStoreOptions = {
  keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY,
};

export const secureTokenStore: TokenStore = {
  read: () => SecureStore.getItemAsync(KEY, OPTIONS),
  write: (refreshToken) => SecureStore.setItemAsync(KEY, refreshToken, OPTIONS),
  remove: () => SecureStore.deleteItemAsync(KEY, OPTIONS),
};
