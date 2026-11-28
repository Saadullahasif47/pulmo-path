// The sign-up age rule on the phone, the same as the API's (services/api/app/domains/auth/age.py,
// safety case S23). The API enforces it; the phone checks first so nothing is sent for a minor.

export const MINIMUM_AGE = 18;
export const EARLIEST_BIRTH_YEAR = 1900;

export type AgeDecision = 'adult' | 'confirmation_needed' | 'under_18' | 'invalid_year';

export function checkAge(
  birthYearText: string,
  confirmsAdult: boolean,
  currentYear: number,
): AgeDecision {
  if (!/^\d{4}$/.test(birthYearText.trim())) return 'invalid_year';
  const birthYear = Number(birthYearText.trim());
  if (birthYear < EARLIEST_BIRTH_YEAR || birthYear > currentYear) return 'invalid_year';
  const years = currentYear - birthYear;
  if (years < MINIMUM_AGE) return 'under_18';
  if (years === MINIMUM_AGE && !confirmsAdult) return 'confirmation_needed';
  return 'adult';
}
