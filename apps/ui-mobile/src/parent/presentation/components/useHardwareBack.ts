import { useEffect, useRef } from 'react';
import { BackHandler } from 'react-native';
import { dispatchHardwareBack, fallbackForStep, pushScreenBack, screenBack, setBackFallback } from '../navigation/hardwareBack';
import type { AppStep } from '../navigation/workflowTypes';

/** While a screen shows a back arrow, the Android back button does the same. */
export function useScreenBack(onBack: (() => void) | undefined, disabled = false): void {
  // The newest callback is read at press time, so the screen keeps its place in the stack across renders.
  const latest = useRef({ onBack, disabled });
  latest.current = { onBack, disabled };
  const active = onBack !== undefined;

  useEffect(() => {
    if (!active) return undefined;
    return pushScreenBack(() => screenBack(() => latest.current.onBack?.(), latest.current.disabled)());
  }, [active]);
}

/** Installed once: the one system listener, and the answer for screens without an arrow. */
export function useAppBack(step: AppStep, goHome: () => void): void {
  const latest = useRef({ step, goHome });
  latest.current = { step, goHome };

  useEffect(() => {
    const removeFallback = setBackFallback(() => {
      const decision = fallbackForStep(latest.current.step);
      if (decision === 'home') latest.current.goHome();
      return decision !== 'system';
    });
    const subscription = BackHandler.addEventListener('hardwareBackPress', dispatchHardwareBack);
    return () => {
      subscription.remove();
      removeFallback();
    };
  }, []);
}
