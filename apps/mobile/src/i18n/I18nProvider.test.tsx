import { describe, expect, it } from '@jest/globals';
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import { Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Screen } from '../design-system/components';
import type { KeyValueStore } from '../sync/outbox';
import { I18nProvider, LOCALE_KEY, useI18n } from './I18nProvider';
import { MESSAGES } from './messages';

const METRICS = {
  frame: { x: 0, y: 0, width: 390, height: 844 },
  insets: { top: 0, left: 0, right: 0, bottom: 0 },
};

function mapStore(
  initial: Record<string, string> = {},
): KeyValueStore & { data: Record<string, string> } {
  const data = { ...initial };
  return {
    data,
    get: async (key) => data[key] ?? null,
    set: async (key, value) => {
      data[key] = value;
    },
    remove: async (key) => {
      delete data[key];
    },
  };
}

function Probe() {
  const { locale } = useI18n();
  return <Text testID="locale">{locale}</Text>;
}

function app(store: KeyValueStore) {
  return render(
    <SafeAreaProvider initialMetrics={METRICS}>
      <I18nProvider store={store}>
        <Screen>
          <Probe />
        </Screen>
      </I18nProvider>
    </SafeAreaProvider>,
  );
}

describe('language choice', () => {
  it('the top-bar button moves English -> Urdu -> Roman Urdu -> English and is remembered', async () => {
    const store = mapStore({ [LOCALE_KEY]: 'en-PK' });
    await app(store);
    await waitFor(() => expect(screen.getByTestId('locale').props.children).toBe('en-PK'));

    await fireEvent.press(
      screen.getByRole('button', { name: MESSAGES['en-PK']['language.change'] }),
    );
    expect(screen.getByTestId('locale').props.children).toBe('ur-PK');
    await fireEvent.press(
      screen.getByRole('button', { name: MESSAGES['ur-PK']['language.change'] }),
    );
    expect(screen.getByTestId('locale').props.children).toBe('ur-Latn-PK');
    await fireEvent.press(
      screen.getByRole('button', { name: MESSAGES['ur-Latn-PK']['language.change'] }),
    );
    expect(screen.getByTestId('locale').props.children).toBe('en-PK');
    await waitFor(() => expect(store.data[LOCALE_KEY]).toBe('en-PK'));
  });

  it('opens in the saved language and ignores anything that is not one of ours', async () => {
    await app(mapStore({ [LOCALE_KEY]: 'ur-Latn-PK' }));
    await waitFor(() => expect(screen.getByTestId('locale').props.children).toBe('ur-Latn-PK'));
  });

  it('keeps the device language when the saved value is unknown', async () => {
    const store = mapStore({ [LOCALE_KEY]: 'fr-FR' });
    await app(store);
    await waitFor(() =>
      expect(['en-PK', 'ur-PK', 'ur-Latn-PK']).toContain(
        screen.getByTestId('locale').props.children,
      ),
    );
    expect(screen.getByTestId('locale').props.children).not.toBe('fr-FR');
  });
});
