// Pakistani mobile numbers as people type them (0300 1234567, 300-1234567, +92 300 1234567,
// 0092...) to the E.164 form the API accepts (+923001234567). Anything else is refused.

export function toE164Pakistan(input: string): string | null {
  const digits = input.replace(/[\s\-()]/g, '');
  const match = /^(?:\+92|0092|92|0)?(3\d{9})$/.exec(digits);
  return match ? `+92${match[1]}` : null;
}
