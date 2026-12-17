export const MIN_CHILD_AGE_MONTHS = 36;
export const MAX_CHILD_AGE_MONTHS = 71;
export const CHILD_AGE_RANGE_MESSAGE = 'Tuổi phải nằm trong khoảng 36–71 tháng.';

export const PRESCHOOL_AGE_NOTICE = 'Ứng dụng hiện dành cho bé 36–71 tháng (3 đến dưới 6 tuổi)';

export function isSupportedChildAge(ageMonths: number): boolean {
  return Number.isInteger(ageMonths) && ageMonths >= MIN_CHILD_AGE_MONTHS && ageMonths <= MAX_CHILD_AGE_MONTHS;
}
