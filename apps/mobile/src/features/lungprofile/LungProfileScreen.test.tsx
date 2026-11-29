import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { LungProfile } from '../../api/generated';
import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { LungProfileScreen } from './LungProfileScreen';

jest.mock('../../api/generated', () => ({
  lungProfile: jest.fn(),
  setLungProfile: jest.fn(),
  respiratoryProfile: jest.fn(() => Promise.resolve({ error: { code: 'not_found' } })),
  setRespiratoryProfile: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));

type Reply = { data?: unknown; error?: unknown };
const lungProfile = api.lungProfile as unknown as jest.Mock<() => Promise<Reply>>;
const setLungProfile = api.setLungProfile as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const en = MESSAGES['en-PK'];

const profile = (tb_history: LungProfile['tb_history'], first = false): LungProfile => ({
  tb_history,
  tb_history_source: 'self_report',
  care_referral_first: first,
  updated_at: null,
});

describe('LungProfileScreen', () => {
  beforeEach(() => {
    lungProfile.mockReset();
    setLungProfile.mockReset();
  });

  it('saves the TB history and puts the referral notice first on treatment (S49)', async () => {
    lungProfile.mockResolvedValue({ data: profile('unknown') });
    setLungProfile.mockResolvedValue({ data: profile('on_treatment', true) });
    await renderScreen(<LungProfileScreen onEmergency={jest.fn()} />);
    await waitFor(() => expect(lungProfile).toHaveBeenCalled());
    expect(screen.queryByText(en['profile.referralPending'])).toBeNull();

    await fireEvent.press(screen.getByRole('button', { name: en['tb.on_treatment'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['profile.save'] }));

    expect(await screen.findByText(en['profile.referralPending'])).toBeTruthy();
    expect(setLungProfile).toHaveBeenCalledWith({ body: { tb_history: 'on_treatment' } });
    expect(screen.getByText(en['profile.saved'])).toBeTruthy();
    expect(screen.getByText(en['profile.selfReport'])).toBeTruthy();
  });

  it('never shows a tier while the rules are unsigned (S47)', async () => {
    lungProfile.mockResolvedValue({ data: profile('treated_lt_2y') });
    await renderScreen(<LungProfileScreen onEmergency={jest.fn()} />);

    expect(await screen.findByText(en['profile.noTier'])).toBeTruthy();
  });

  it('says when the profile cannot be loaded', async () => {
    lungProfile.mockRejectedValue(new TypeError('Network request failed'));
    await renderScreen(<LungProfileScreen onEmergency={jest.fn()} />);

    expect(await screen.findByText(en['error.network'])).toBeTruthy();
  });
});
