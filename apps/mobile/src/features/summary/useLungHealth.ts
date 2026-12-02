import { useCallback, useEffect, useState } from 'react';

import { call } from '../../api/errors';
import {
  lungProfile,
  myXrayUploads,
  peakFlow,
  respiratoryProfile,
  symptomHistory,
} from '../../api/generated';
import { type LungHealth, type LungHealthInput, latestXrayResult, lungHealth } from './lungHealth';

export type LungHealthState = {
  health: LungHealth | null;
  input: LungHealthInput | null;
  /** True when the server could not be reached for every source. */
  offline: boolean;
  reload: () => void;
};

/**
 * Loads the four sources in parallel and builds the summary. X-rays are asked for only when Lung
 * Check is on for this build and server; anything that fails counts as "no data", never as a
 * guess.
 */
export function useLungHealth(withXrays: boolean): LungHealthState {
  const [state, setState] = useState<Omit<LungHealthState, 'reload'>>({
    health: null,
    input: null,
    offline: false,
  });
  const [round, setRound] = useState(0);
  const reload = useCallback(() => setRound((n) => n + 1), []);

  useEffect(() => {
    let active = true;
    void Promise.all([
      call(() => respiratoryProfile()),
      call(() => lungProfile()),
      call(() => symptomHistory()),
      call(() => peakFlow()),
      withXrays ? call(() => myXrayUploads()) : Promise.resolve(null),
    ]).then(([respiratory, lung, symptoms, flows, xrays]) => {
      if (!active) return;
      const input: LungHealthInput = {
        respiratory: respiratory.ok ? respiratory.data : null,
        lung: lung.ok ? lung.data : null,
        symptoms: symptoms.ok ? symptoms.data : null,
        peakFlow: flows.ok ? flows.data : [],
        xray: xrays?.ok ? latestXrayResult(xrays.data) : null,
      };
      const offline = [respiratory, lung, symptoms, flows].every(
        (r) => !r.ok && r.code === 'network',
      );
      setState({ health: lungHealth(input), input, offline });
    });
    return () => {
      active = false;
    };
  }, [withXrays, round]);

  return { ...state, reload };
}
