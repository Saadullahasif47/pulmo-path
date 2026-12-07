import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { LungProfile, RespiratoryProfile } from '../../api/generated';
import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { lungHealth } from '../summary/lungHealth';
import { SUMMARY_TEXT } from '../summary/summaryText';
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
const setRespiratoryProfile = api.setRespiratoryProfile as unknown as jest.Mock<
  (o: unknown) => Promise<Reply>
>;
const en = MESSAGES['en-PK'];
const summary = SUMMARY_TEXT['en-PK'];

const profile = (tb_history: LungProfile['tb_history'], first = false): LungProfile => ({
  tb_history,
  tb_history_source: 'self_report',
  care_referral_first: first,
  updated_at: null,
});

// Labelled fixture answers, not a real person's data.
const RESPIRATORY: RespiratoryProfile = {
  conditions: ['asthma'],
  inhalers: ['reliever'],
  sensitive_group: true,
  smoke_exposure: [],
  smoking: 'never',
  symptoms: [],
  symptoms_reported_at: null,
  tb_test_advised: false,
  triggers: ['dust'],
  updated_at: '2026-12-02T09:00:00Z',
};

describe('LungProfileScreen', () => {
  beforeEach(() => {
    lungProfile.mockReset();
    setLungProfile.mockReset();
  });

  it('puts the lung health summary first and the profile overview below it', async () => {
    lungProfile.mockResolvedValue({ data: profile('never') });
    const health = lungHealth({
      respiratory: RESPIRATORY,
      lung: profile('never'),
      symptoms: null,
      peakFlow: [],
      xray: null,
    });
    await renderScreen(
      <LungProfileScreen onEmergency={jest.fn()} health={health} respiratory={RESPIRATORY} />,
    );

    expect(screen.getByTestId('lung-health')).toBeTruthy();
    expect(screen.getByText(summary['level.fair'])).toBeTruthy();
    expect(screen.getByTestId('profile-overview')).toBeTruthy();
    expect(screen.getByText('Asthma')).toBeTruthy();
    expect(screen.getByRole('button', { name: summary.updateProfile })).toBeTruthy();
    expect(screen.queryByText(en['profile.noTier'])).toBeNull();
  });

  it('offers to create a profile when there is none, and saves the TB history', async () => {
    lungProfile.mockResolvedValue({ data: profile('unknown') });
    setLungProfile.mockResolvedValue({ data: profile('on_treatment', true) });
    await renderScreen(<LungProfileScreen onEmergency={jest.fn()} />);
    await waitFor(() => expect(lungProfile).toHaveBeenCalled());

    await fireEvent.press(screen.getByRole('button', { name: summary.createProfile }));
    await fireEvent.press(screen.getByRole('button', { name: en['tb.on_treatment'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['profile.save'] }));

    expect(setLungProfile).toHaveBeenCalledWith({ body: { tb_history: 'on_treatment' } });
    expect(await screen.findByText(en['profile.saved'])).toBeTruthy();
    expect(screen.queryByText(en['profile.referralPending'])).toBeNull();
  });

  it('says when the profile cannot be loaded', async () => {
    lungProfile.mockRejectedValue(new TypeError('Network request failed'));
    await renderScreen(<LungProfileScreen onEmergency={jest.fn()} />);

    expect(await screen.findByText(en['error.network'])).toBeTruthy();
  });

  it('resets the profile after a confirmation and keeps it when cancelled', async () => {
    lungProfile.mockResolvedValue({ data: profile('never') });
    setLungProfile.mockResolvedValue({ data: profile('unknown') });
    setRespiratoryProfile.mockResolvedValue({ data: { ...RESPIRATORY, conditions: [] } });
    const onChanged = jest.fn();
    await renderScreen(
      <LungProfileScreen onEmergency={jest.fn()} respiratory={RESPIRATORY} onChanged={onChanged} />,
    );

    await fireEvent.press(screen.getByRole('button', { name: en['profile.reset'] }));
    expect(screen.getByText(en['profile.resetConfirm'])).toBeTruthy();
    await fireEvent.press(screen.getByRole('button', { name: en['profile.resetCancel'] }));
    expect(setRespiratoryProfile).not.toHaveBeenCalled();

    await fireEvent.press(screen.getByRole('button', { name: en['profile.reset'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['profile.resetYes'] }));

    expect(await screen.findByText(en['profile.resetDone'])).toBeTruthy();
    expect(setRespiratoryProfile).toHaveBeenCalledWith({
      body: {
        conditions: [],
        smoking: 'unknown',
        smoke_exposure: [],
        triggers: [],
        inhalers: [],
        symptoms: [],
      },
    });
    expect(setLungProfile).toHaveBeenCalledWith({ body: { tb_history: 'unknown' } });
    expect(onChanged).toHaveBeenCalled();
  });

  it('treats a profile with every answer cleared as no profile', async () => {
    lungProfile.mockResolvedValue({ data: profile('unknown') });
    const cleared: RespiratoryProfile = {
      ...RESPIRATORY,
      conditions: [],
      smoking: 'unknown',
      triggers: [],
      inhalers: [],
      symptoms: [],
    };
    await renderScreen(<LungProfileScreen onEmergency={jest.fn()} respiratory={cleared} />);
    await waitFor(() => expect(lungProfile).toHaveBeenCalled());

    expect(screen.getByRole('button', { name: summary.createProfile })).toBeTruthy();
    expect(screen.queryByRole('button', { name: en['profile.reset'] })).toBeNull();
  });
});
