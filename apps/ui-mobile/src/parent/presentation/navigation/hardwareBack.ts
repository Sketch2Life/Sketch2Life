import type { AppStep } from './workflowTypes';

/**
 * The Android back button. Without this it leaves the app, and leaving signs the parent out. The screen on top
 * answers first; a screen with no back arrow is decided by the step.
 */
export type BackHandlerFn = () => boolean;

const screenHandlers: BackHandlerFn[] = [];
let fallbackHandler: BackHandlerFn | null = null;

/** A screen's arrow as a back handler: while the arrow is disabled the parent stays where they are. */
export function screenBack(onBack: () => void, disabled: boolean): BackHandlerFn {
  return () => {
    if (!disabled) onBack();
    return true;
  };
}

export function pushScreenBack(handler: BackHandlerFn): () => void {
  screenHandlers.push(handler);
  return () => {
    const at = screenHandlers.lastIndexOf(handler);
    if (at >= 0) screenHandlers.splice(at, 1);
  };
}

export function setBackFallback(handler: BackHandlerFn): () => void {
  fallbackHandler = handler;
  return () => {
    if (fallbackHandler === handler) fallbackHandler = null;
  };
}

/** True when the app handled the press; false leaves it to the system. */
export function dispatchHardwareBack(): boolean {
  const top = screenHandlers[screenHandlers.length - 1];
  if (top) return top();
  return fallbackHandler ? fallbackHandler() : false;
}

export function fallbackForStep(step: AppStep): 'home' | 'stay' | 'system' {
  if (step === 'home' || step === 'auth') return 'system';
  if (step === 'profile' || step === 'lesson-library' || step === 'history') return 'home';
  return 'stay';
}
