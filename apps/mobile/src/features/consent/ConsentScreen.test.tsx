import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { ConsentDocument, ConsentRecord } from '../../api/generated';
import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { ConsentScreen } from './ConsentScreen';

jest.mock('../../api/generated', () => ({
  documents: jest.fn(),
  myConsents: jest.fn(),
  decide: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));

type Reply = { data?: unknown; error?: unknown };
const documents = api.documents as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const myConsents = api.myConsents as unknown as jest.Mock<() => Promise<Reply>>;
const decide = api.decide as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const en = MESSAGES['en-PK'];

const TERMS: ConsentDocument = {
  consent_type: 'app_terms',
  version: 't1',
  language: 'en-PK',
  title: 'Fixture terms',
  body: 'Fixture text (not a real consent).',
  body_sha256: 'x',
  published_at: '2026-11-28T00:00:00Z',
};

function decided(granted: boolean): ConsentRecord {
  return {
    id: '1',
    consent_type: 'app_terms',
    document_version: 't1',
    granted,
    granted_at: '2026-11-28T00:00:00Z',
    withdrawn_at: null,
  };
}

describe('ConsentScreen', () => {
  beforeEach(() => {
    documents.mockReset();
    myConsents.mockReset();
    decide.mockReset();
  });

  it('asks for the terms in the person language and continues once they agree', async () => {
    documents.mockResolvedValue({ data: [TERMS] });
    myConsents.mockResolvedValueOnce({ data: [] }).mockResolvedValue({ data: [decided(true)] });
    decide.mockResolvedValue({ data: decided(true) });
    const onDone = jest.fn();
    await renderScreen(<ConsentScreen onDone={onDone} onEmergency={jest.fn()} />, 'en-PK');

    expect(await screen.findByText('Fixture terms')).toBeTruthy();
    expect(documents).toHaveBeenCalledWith({ query: { language: 'en-PK' } });
    await fireEvent.press(screen.getByRole('button', { name: en['consent.agree'] }));

    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(decide).toHaveBeenCalledWith({
      body: { consent_type: 'app_terms', document_version: 't1', language: 'en-PK', granted: true },
    });
  });

  it('does not let the app be used when the terms are declined', async () => {
    documents.mockResolvedValue({ data: [TERMS] });
    myConsents.mockResolvedValueOnce({ data: [] }).mockResolvedValue({ data: [decided(false)] });
    decide.mockResolvedValue({ data: decided(false) });
    const onDone = jest.fn();
    await renderScreen(<ConsentScreen onDone={onDone} onEmergency={jest.fn()} />);

    await fireEvent.press(await screen.findByRole('button', { name: en['consent.decline'] }));

    expect(await screen.findByText(en['consent.declined'])).toBeTruthy();
    expect(onDone).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByRole('button', { name: en['consent.review'] }));
    expect(screen.getByText('Fixture terms')).toBeTruthy();
  });

  it('stops when no terms are published in the language', async () => {
    documents.mockResolvedValue({ data: [] });
    myConsents.mockResolvedValue({ data: [] });
    const onDone = jest.fn();
    await renderScreen(<ConsentScreen onDone={onDone} onEmergency={jest.fn()} />, 'ur-PK');

    expect(await screen.findByText(MESSAGES['ur-PK']['consent.unavailable'])).toBeTruthy();
    expect(onDone).not.toHaveBeenCalled();
  });

  it('goes straight on when the terms were already agreed', async () => {
    documents.mockResolvedValue({ data: [TERMS] });
    myConsents.mockResolvedValue({ data: [decided(true)] });
    const onDone = jest.fn();
    await renderScreen(<ConsentScreen onDone={onDone} onEmergency={jest.fn()} />);

    await waitFor(() => expect(onDone).toHaveBeenCalled());
  });

  it('offers a retry when the server cannot be reached', async () => {
    documents.mockRejectedValue(new TypeError('Network request failed'));
    myConsents.mockResolvedValue({ data: [] });
    await renderScreen(<ConsentScreen onDone={jest.fn()} onEmergency={jest.fn()} />);

    expect(await screen.findByText(en['error.network'])).toBeTruthy();
    expect(screen.getByRole('button', { name: en['common.retry'] })).toBeTruthy();
  });
});
