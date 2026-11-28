import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import { MESSAGES } from '../../i18n/messages';
import { memoryStore, renderScreen } from '../../testing/render';
import { useOnboarding } from '../onboarding/OnboardingProvider';
import { Session } from './session';
import { SignInScreen } from './SignInScreen';

jest.mock('../../api/generated', () => ({
  requestOtp: jest.fn(),
  signInWithOtp: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));

type Reply = { data?: unknown; error?: unknown };
const requestOtp = api.requestOtp as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const signInWithOtp = api.signInWithOtp as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const en = MESSAGES['en-PK'];
const TOKENS = {
  access_token: 'access',
  expires_in: 600,
  refresh_token: 'refresh-token-long-enough-for-the-api',
  session_id: '00000000-0000-0000-0000-000000000001',
};

function Adult({ year }: { year: number }) {
  const { adult, setAdult } = useOnboarding();
  if (adult === null) setAdult({ birthYear: year, confirmsAdult: false });
  return null;
}

async function start(store = memoryStore()) {
  const handlers = { onSignedIn: jest.fn(), onNeedsAge: jest.fn(), onEmergency: jest.fn() };
  const session = new Session(store, async () => ({ ok: false, code: 'none' }));
  await renderScreen(
    <>
      <Adult year={1990} />
      <SignInScreen {...handlers} />
    </>,
    'en-PK',
    session,
  );
  return handlers;
}

async function enterNumberAndCode(number: string, code = '123456') {
  await fireEvent.changeText(screen.getByLabelText(en['signIn.phone']), number);
  await fireEvent.press(screen.getByRole('button', { name: en['signIn.sendCode'] }));
  const codeField = await screen.findByLabelText(en['signIn.code']);
  await fireEvent.changeText(codeField, code);
  await fireEvent.press(screen.getByRole('button', { name: en['signIn.verify'] }));
}

describe('SignInScreen', () => {
  beforeEach(() => {
    requestOtp.mockReset();
    signInWithOtp.mockReset();
    requestOtp.mockResolvedValue({ data: { status: 'sent' } });
  });

  it('signs in with the number in E.164, the code and the birth year', async () => {
    signInWithOtp.mockResolvedValue({ data: TOKENS });
    const store = memoryStore();
    const { onSignedIn } = await start(store);

    await enterNumberAndCode('0300 1234567');

    await waitFor(() => expect(onSignedIn).toHaveBeenCalled());
    expect(requestOtp).toHaveBeenCalledWith({ body: { phone: '+923001234567' } });
    expect(signInWithOtp).toHaveBeenCalledWith({
      body: expect.objectContaining({
        phone: '+923001234567',
        code: '123456',
        birth_year: 1990,
        confirms_adult: false,
      }),
    });
    expect(store.value).toBe(TOKENS.refresh_token);
  });

  it('refuses a number that is not a Pakistani mobile before sending anything', async () => {
    await start();

    await fireEvent.changeText(screen.getByLabelText(en['signIn.phone']), '042 1234567');
    await fireEvent.press(screen.getByRole('button', { name: en['signIn.sendCode'] }));

    expect(screen.getByText(en['error.invalidPhone'])).toBeTruthy();
    expect(requestOtp).not.toHaveBeenCalled();
  });

  it.each([
    ['invalid_code', en['error.invalidCode']],
    ['under_18', en['age.under18']],
    ['rate_limited', en['error.rateLimited']],
    ['something_new', en['error.generic']],
  ])('shows its own words for %s', async (code, text) => {
    signInWithOtp.mockResolvedValue({ error: { code, message: 'server text' } });
    const { onSignedIn } = await start();

    await enterNumberAndCode('03001234567');

    expect(await screen.findByText(text)).toBeTruthy();
    expect(screen.queryByText('server text')).toBeNull();
    expect(onSignedIn).not.toHaveBeenCalled();
  });

  it('sends a new user without a birth year to the age check', async () => {
    signInWithOtp.mockResolvedValue({ error: { code: 'birth_year_required' } });
    const { onNeedsAge } = await start();

    await enterNumberAndCode('03001234567');

    await waitFor(() => expect(onNeedsAge).toHaveBeenCalled());
  });

  it('says when there is no connection', async () => {
    requestOtp.mockRejectedValue(new TypeError('Network request failed'));
    await start();

    await fireEvent.changeText(screen.getByLabelText(en['signIn.phone']), '03001234567');
    await fireEvent.press(screen.getByRole('button', { name: en['signIn.sendCode'] }));

    expect(await screen.findByText(en['error.network'])).toBeTruthy();
  });
});
