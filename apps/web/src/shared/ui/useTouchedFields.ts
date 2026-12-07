import { useCallback, useState } from "react";

/** Tracks which fields lost focus so a FormField shows its inline error only after the user left it. */
export function useTouchedFields() {
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const touch = useCallback((key: string) => {
    setTouched((current) => (current[key] ? current : { ...current, [key]: true }));
  }, []);
  const reset = useCallback(() => setTouched({}), []);
  const errorFor = (key: string, invalid: boolean, message: string): string | undefined =>
    touched[key] && invalid ? message : undefined;
  return { touch, reset, errorFor };
}
