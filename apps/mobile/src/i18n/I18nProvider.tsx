import { getLocales } from 'expo-localization';
import { createContext, type ReactNode, useContext, useMemo, useState } from 'react';

import { isRtl, type Locale, type MessageKey, MESSAGES, TRANSLATION_STATUS } from './messages';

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
}: {
  children: ReactNode;
  initialLocale?: Locale;
}) {
  const [locale, setLocale] = useState<Locale>(() => initialLocale ?? deviceLocale());
  const value = useMemo<I18n>(
    () => ({
      locale,
      rtl: isRtl(locale),
      isDraftTranslation: TRANSLATION_STATUS[locale] === 'draft_pending_review',
      setLocale,
      t: (key, values) => fill(MESSAGES[locale][key], values),
    }),
    [locale],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18n {
  const value = useContext(I18nContext);
  if (value === null) throw new Error('useI18n must be used inside I18nProvider');
  return value;
}
