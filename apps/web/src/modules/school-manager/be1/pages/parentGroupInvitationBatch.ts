export const MAX_PARENT_GROUP_INVITATIONS = 50;

const parentEmailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isParentEmail(value: string): boolean {
  return value.length <= 254 && parentEmailPattern.test(value);
}

export function parseParentEmails(value: string): string[] {
  const seen = new Set<string>();
  const emails: string[] = [];

  for (const token of value.split(/[\s,;]+/)) {
    const email = token.trim().toLowerCase();
    if (!email || seen.has(email)) continue;
    seen.add(email);
    emails.push(email);
  }

  return emails;
}
