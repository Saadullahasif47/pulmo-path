import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { XrayResult, XrayUpload } from '../../api/generated';
import { LOCALES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { EXAMPLE_RESULT, MyXraysScreen } from './MyXraysScreen';
import { XrayResultView } from './XrayResultView';
import { XRAY_KEYS, XRAY_TEXT } from './xrayText';

jest.mock('../../api/generated', () => ({
  myXrayUploads: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));

type Reply = { data?: unknown; error?: unknown };
const myXrayUploads = api.myXrayUploads as unknown as jest.Mock<() => Promise<Reply>>;
const en = XRAY_TEXT['en-PK'];

const upload = (over: Partial<XrayUpload> = {}): XrayUpload => ({
  upload_id: '00000000-0000-4000-8000-000000000001',
  received_at: '2026-11-29T12:00:00Z',
  width: 300,
  height: 400,
  status: 'awaiting_model',
  result: null,
  ...over,
});

describe('X-ray texts', () => {
  it.each(LOCALES)('%s has every key, never "safe", never "you have TB"', (locale) => {
    for (const key of XRAY_KEYS) {
      const text = XRAY_TEXT[locale][key];
      expect(text.trim().length).toBeGreaterThan(0);
      expect(text.toLowerCase()).not.toMatch(/\bsafe\b|(?<!does not mean )you have tb/);
    }
  });
});

describe('MyXraysScreen', () => {
  beforeEach(() => {
    myXrayUploads.mockReset();
  });

  it('lists uploads waiting for the model and shows the example only under its banner', async () => {
    myXrayUploads.mockResolvedValue({ data: [upload()] });
    const onAddXray = jest.fn();
    await renderScreen(<MyXraysScreen onEmergency={jest.fn()} onAddXray={onAddXray} />);
    await waitFor(() => expect(myXrayUploads).toHaveBeenCalled());

    expect(await screen.findByTestId('latest-waiting')).toBeTruthy();
    expect(screen.getAllByText(en['status.awaiting_model']).length).toBeGreaterThan(0);
    expect(screen.queryByTestId('xray-result')).toBeNull();
    await fireEvent.press(screen.getByRole('button', { name: en.example }));
    expect(screen.getByTestId('example-banner')).toBeTruthy();
    await fireEvent.press(screen.getByRole('button', { name: en.addXray }));
    expect(onAddXray).toHaveBeenCalled();
  });

  it('says when there are no uploads', async () => {
    myXrayUploads.mockResolvedValue({ data: [] });
    await renderScreen(<MyXraysScreen onEmergency={jest.fn()} onAddXray={jest.fn()} />);
    expect(await screen.findByText(en.empty)).toBeTruthy();
  });

  it('shows the newest real result first, in full', async () => {
    myXrayUploads.mockResolvedValue({
      data: [
        upload({ status: 'result_ready', result: { ...EXAMPLE_RESULT, model_version: 'v1' } }),
      ],
    });
    await renderScreen(<MyXraysScreen onEmergency={jest.fn()} onAddXray={jest.fn()} />);
    expect(await screen.findByTestId('xray-result')).toBeTruthy();
    expect(screen.getByText(en.latestResult)).toBeTruthy();
    expect(screen.queryByTestId('example-banner')).toBeNull();
  });
});

describe('XrayResultView', () => {
  it('shows the decision, next step, score and the involved zones at 0.5 and above', async () => {
    await renderScreen(<XrayResultView result={EXAMPLE_RESULT} locale="en-PK" />);

    expect(screen.getByText(en['decision.screen-positive-research'])).toBeTruthy();
    expect(screen.getByText(en['next.screen-positive-research'])).toBeTruthy();
    expect(screen.getByText('Research score: 82 out of 100')).toBeTruthy();
    expect(screen.getByTestId('zone-RU-involved')).toBeTruthy();
    expect(screen.getByTestId('zone-LU-involved')).toBeTruthy();
    expect(screen.getByTestId('zone-RM')).toBeTruthy(); // 0.34: not involved
  });

  it('explains a rejected photo without a score or zones', async () => {
    const rejected: XrayResult = {
      decision_state: 'rejected-quality',
      quality_reasons: ['blurred', 'glare'],
      calibrated_score: null,
      zone_probabilities: null,
      involved_zone_count: null,
      model_version: 'v1',
    };
    await renderScreen(<XrayResultView result={rejected} locale="en-PK" />);

    expect(screen.getByText('Why: the photo is blurred, there is glare on the photo')).toBeTruthy();
    expect(screen.queryByText(/Research score/)).toBeNull();
    expect(screen.queryByTestId('zone-RU')).toBeNull();
  });
});
