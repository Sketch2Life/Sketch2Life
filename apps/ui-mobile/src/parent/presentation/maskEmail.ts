/** Shows an address as `la***@school.vn` so a full email is never on screen. Same shape as the API's `email_masked`. */
export function maskEmail(email: string): string {
  const at = email.lastIndexOf("@");
  return at > 0 ? `${email.slice(0, Math.min(at, 2))}***${email.slice(at)}` : email;
}
