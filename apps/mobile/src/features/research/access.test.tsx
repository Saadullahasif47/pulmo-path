import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { renderHook, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { Features } from '../../api/generated';
import { NO_RESEARCH, researchAccess, useResearchAccess } from './access';

jest.mock('../../api/generated', () => ({ features: jest.fn() }));

type Reply = { data?: unknown; error?: unknown };
const features = api.features as unknown as jest.Mock<() => Promise<Reply>>;

const server = (values: Partial<Features>): Features => ({
  sandbox: true,
  research_lab: true,
  lung_check: false,
  ...values,
});

describe('research access (S48, S58)', () => {
  beforeEach(() => {
    features.mockReset();
  });

  it('needs a sandbox build and a sandbox server that enables the lab', () => {
    expect(researchAccess(false, server({ lung_check: true }))).toEqual(NO_RESEARCH);
    expect(researchAccess(true, null)).toEqual(NO_RESEARCH);
    expect(researchAccess(true, server({ sandbox: false }))).toEqual(NO_RESEARCH);
    expect(researchAccess(true, server({ research_lab: false }))).toEqual(NO_RESEARCH);
    expect(researchAccess(true, server({}))).toEqual({ researchLab: true, lungCheck: false });
    expect(researchAccess(true, server({ lung_check: true }))).toEqual({
      researchLab: true,
      lungCheck: true,
    });
  });

  it('a store build never asks the server', async () => {
    const { result } = await renderHook(() => useResearchAccess(false));

    expect(result.current).toEqual({ ...NO_RESEARCH, checked: true });
    expect(features).not.toHaveBeenCalled();
  });

  it('a sandbox build opens the lab only when the server says so', async () => {
    features.mockResolvedValue({ data: server({}) });

    const { result } = await renderHook(() => useResearchAccess(true));

    await waitFor(() => expect(result.current.researchLab).toBe(true));
  });

  it('stays closed when the server cannot be reached', async () => {
    features.mockRejectedValue(new TypeError('Network request failed'));

    const { result } = await renderHook(() => useResearchAccess(true));

    await waitFor(() => expect(result.current.checked).toBe(true));
    expect(result.current).toEqual({ ...NO_RESEARCH, checked: true });
  });
});
