/** Test helper: the cozy Select keeps a hidden native <select> right before its combobox button. */
export function selectOf(element: HTMLElement): HTMLSelectElement {
  if (element instanceof HTMLSelectElement) return element;
  const native = element.previousElementSibling;
  if (native instanceof HTMLSelectElement) return native;
  throw new Error("No native select found for this Select trigger");
}
