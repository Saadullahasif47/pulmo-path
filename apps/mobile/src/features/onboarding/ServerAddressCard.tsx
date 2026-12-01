import { useState } from 'react';

import { apiBaseUrl, setServerAddress } from '../../api/config';
import { normaliseServerAddress, saveServerAddress } from '../../api/serverAddress';
import { Body, Button, Card, Field, Subtitle } from '../../design-system/components';
import { useI18n } from '../../i18n/I18nProvider';
import { secureKeyValueStore } from '../../storage/secureKeyValueStore';
import type { KeyValueStore } from '../../sync/outbox';

/**
 * Demo (sandbox) builds only: type in the laptop's address at the venue, because a phone hotspot
 * hands out a different address each time. The choice is kept on this phone.
 */
export function ServerAddressCard({ store = secureKeyValueStore }: { store?: KeyValueStore }) {
  const { t } = useI18n();
  const [text, setText] = useState('');
  const [current, setCurrent] = useState(apiBaseUrl);
  const [invalid, setInvalid] = useState(false);

  const save = async () => {
    const address = normaliseServerAddress(text);
    if (address === null || !setServerAddress(address)) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    setCurrent(address);
    await saveServerAddress(store, address);
  };

  return (
    <Card>
      <Subtitle>{t('server.title')}</Subtitle>
      <Body tone="muted">{t('server.hint')}</Body>
      <Field
        label={t('server.title')}
        value={text}
        onChangeText={setText}
        placeholder="192.168.43.20:8000"
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType="url"
      />
      {invalid ? <Body tone="error">{t('server.invalid')}</Body> : null}
      <Button
        label={t('server.save')}
        variant="secondary"
        icon="lan-connect"
        onPress={() => void save()}
      />
      <Body tone="muted">{t('server.current', { address: current })}</Body>
    </Card>
  );
}
