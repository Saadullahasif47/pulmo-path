import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text } from 'react-native';

import { call } from '../../api/errors';
import { type ConsentDocument, decide, documents, myConsents } from '../../api/generated';
import { Body, Button, Card, Loading, Notice, Screen, Title } from '../../design-system/components';
import { colors, radius, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { MessageKey } from '../../i18n/messages';
import { type AskedDocument, pendingDocuments, REQUIRED, termsAccepted } from './consents';

type State =
  | { kind: 'loading' }
  | { kind: 'error'; message: MessageKey }
  | { kind: 'ask'; document: AskedDocument }
  | { kind: 'unavailable' }
  | { kind: 'declined'; terms: AskedDocument };

/**
 * Shows each published consent of the start set, in the person's language, one at a time.
 * The app is usable only once the current app terms are granted (Section 7).
 */
export function ConsentScreen({
  onDone,
  onEmergency,
}: {
  onDone: () => void;
  onEmergency: () => void;
}) {
  const { t, locale } = useI18n();
  const [state, setState] = useState<State>({ kind: 'loading' });

  // What to show next, from the published documents and the person's decisions.
  const resolve = useCallback(async (): Promise<State | 'done'> => {
    const [docs, records] = await Promise.all([
      call(() => documents({ query: { language: locale } })),
      call(() => myConsents()),
    ]);
    if (!docs.ok || !records.ok) {
      const code = !docs.ok ? docs.code : !records.ok ? records.code : 'unknown';
      return { kind: 'error', message: code === 'network' ? 'error.network' : 'error.generic' };
    }
    const terms = docs.data.find((d: ConsentDocument) => d.consent_type === REQUIRED);
    if (terms === undefined) return { kind: 'unavailable' };
    const next = pendingDocuments(docs.data, records.data)[0];
    if (next !== undefined) return { kind: 'ask', document: next };
    if (termsAccepted(docs.data, records.data)) return 'done';
    return { kind: 'declined', terms: { ...terms, consent_type: REQUIRED } };
  }, [locale]);

  const apply = useCallback(
    (next: State | 'done') => (next === 'done' ? onDone() : setState(next)),
    [onDone],
  );

  useEffect(() => {
    let active = true;
    void resolve().then((next) => {
      if (active) apply(next);
    });
    return () => {
      active = false;
    };
  }, [resolve, apply]);

  const load = async () => {
    setState({ kind: 'loading' });
    apply(await resolve());
  };

  const answer = async (document: AskedDocument, granted: boolean) => {
    setState({ kind: 'loading' });
    const result = await call(() =>
      decide({
        body: {
          consent_type: document.consent_type,
          document_version: document.version,
          language: document.language,
          granted,
        },
      }),
    );
    if (!result.ok) {
      setState({
        kind: 'error',
        message: result.code === 'network' ? 'error.network' : 'error.generic',
      });
      return;
    }
    await load();
  };

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('consent.title')}</Title>
      {state.kind === 'loading' ? <Loading label={t('common.loading')} /> : null}
      {state.kind === 'error' ? (
        <>
          <Body tone="error">{t(state.message)}</Body>
          <Button label={t('common.retry')} icon="refresh" onPress={() => void load()} />
        </>
      ) : null}
      {state.kind === 'unavailable' ? (
        <Notice icon="file-clock-outline" tone="info">
          {t('consent.unavailable')}
        </Notice>
      ) : null}
      {state.kind === 'declined' ? (
        <>
          <Body>{t('consent.declined')}</Body>
          <Button
            label={t('consent.review')}
            onPress={() => setState({ kind: 'ask', document: state.terms })}
          />
        </>
      ) : null}
      {state.kind === 'ask' ? (
        <Card style={styles.document}>
          <Text accessibilityRole="header" style={styles.documentTitle}>
            {state.document.title}
          </Text>
          <Body tone="muted">
            {t(state.document.consent_type === REQUIRED ? 'consent.required' : 'consent.optional')}
          </Body>
          <Text style={styles.documentBody}>{state.document.body}</Text>
          <Button
            label={t('consent.agree')}
            icon="check"
            onPress={() => void answer(state.document, true)}
          />
          <Button
            label={t('consent.decline')}
            variant="secondary"
            onPress={() => void answer(state.document, false)}
          />
        </Card>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  document: { gap: spacing.md },
  documentTitle: { fontSize: type.subtitle, fontWeight: '800', color: colors.text },
  documentBody: {
    fontSize: type.body,
    color: colors.text,
    lineHeight: 26,
    backgroundColor: colors.surfaceMuted,
    borderRadius: radius.md,
    padding: spacing.md,
  },
});
