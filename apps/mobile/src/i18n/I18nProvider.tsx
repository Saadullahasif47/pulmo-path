import { getLocales } from 'expo-localization';
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';

import type { KeyValueStore } from '../sync/outbox';
import {
  isRtl,
  type Locale,
  LOCALES,
  type MessageKey,
  MESSAGES,
  TRANSLATION_STATUS,
} from './messages';

/** Where the chosen language is kept on the phone, so the app opens in it next time. */
export const LOCALE_KEY = 'lungguard.locale';

type I18n = {
  locale: Locale;
  rtl: boolean;
  isDraftTranslation: boolean;
  setLocale: (locale: Locale) => void;
  t: (key: MessageKey, values?: Record<string, string | number>) => string;
};

const I18nContext = createContext<I18n | null>(null);

/** Put values into a whole translated sentence ("In {hours} h"); never joins sentences. */
export function fill(text: string, values?: Record<string, string | number>): string {
  if (values === undefined) return text;
  return text.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in values ? String(values[name]) : match,
  );
}

/** The device language if the app has it; otherwise Urdu, the product default (schema). */
export function deviceLocale(): Locale {
  for (const { languageCode, languageScriptCode } of getLocales()) {
    if (languageCode === 'en') return 'en-PK';
    if (languageCode === 'ur') return languageScriptCode === 'Latn' ? 'ur-Latn-PK' : 'ur-PK';
  }
  return 'ur-PK';
}

export function I18nProvider({
  children,
  initialLocale,
  store,
}: {
  children: ReactNode;
  initialLocale?: Locale;
  /** Remembers the chosen language between launches (the app passes the keystore). */
  store?: KeyValueStore;
}) {
  const [locale, setLocaleState] = useState<Locale>(() => initialLocale ?? deviceLocale());

  useEffect(() => {
    if (store === undefined || initialLocale !== undefined) return;
    let active = true;
    store
      .get(LOCALE_KEY)
      .then((saved) => {
        if (active && saved !== null && (LOCALES as readonly string[]).includes(saved)) {
          setLocaleState(saved as Locale);
        }
      })
      .catch(() => undefined); // an unreadable keystore keeps the device language
    return () => {
      active = false;
    };
  }, [store, initialLocale]);

  const setLocale = useCallback(
    (next: Locale) => {
      setLocaleState(next);
      store?.set(LOCALE_KEY, next).catch(() => undefined);
    },
    [store],
  );

  const value = useMemo<I18n>(
    () => ({
      locale,
      rtl: isRtl(locale),
      isDraftTranslation: TRANSLATION_STATUS[locale] === 'draft_pending_review',
      setLocale,
      t: (key, values) => fill(MESSAGES[locale][key], values),
    }),
    [locale, setLocale],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18n {
  const value = useContext(I18nContext);
  if (value === null) throw new Error('useI18n must be used inside I18nProvider');
  return value;
}
