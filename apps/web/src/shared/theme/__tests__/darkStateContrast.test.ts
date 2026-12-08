import { describe, expect, it } from "vitest";

// Vitest blanks imported CSS and jsdom applies no cascade, so the stylesheets are read from disk
// and the colour pairs are computed from the dark tokens. Paths are relative to apps/web.
type Disk = { readFileSync(path: string, encoding: string): string; readdirSync(path: string): string[] };
type Rule = { selector: string; body: string };

async function disk(): Promise<Disk> {
  const fsModule = "node:fs";
  return (await import(/* @vite-ignore */ fsModule)) as Disk;
}

const AA = 4.5;
const DARK_GATE = '[data-theme="dark"]';
const STATE = /:(hover|focus-visible|focus-within|focus|active)\b/;
const MANAGER_STYLES = "src/modules/school-manager/be1/styles";

/** Innermost rules of a stylesheet, so a rule inside @media is returned with its own selector. */
function parseRules(css: string): Rule[] {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, "");
  return [...text.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((match) => ({
    selector: match[1].trim().replace(/\s+/g, " "),
    body: match[2].trim().replace(/\s+/g, " "),
  }));
}

function findRule(rules: Rule[], selectorPart: string): Rule {
  const found = rules.find((rule) => rule.selector.includes(selectorPart));
  if (!found) throw new Error(`No rule for ${selectorPart}`);
  return found;
}

/** Splits a selector list on the commas that are outside :is(...) and [...]. */
function selectorParts(selector: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let current = "";
  for (const char of selector) {
    if (char === "(" || char === "[") depth += 1;
    if (char === ")" || char === "]") depth -= 1;
    if (char === "," && depth === 0) { parts.push(current.trim()); current = ""; } else current += char;
  }
  if (current.trim()) parts.push(current.trim());
  return parts;
}

function darkTokens(tokensCss: string): (name: string) => string {
  const values = new Map<string, string>();
  for (const rule of parseRules(tokensCss)) {
    if (rule.selector !== `html${DARK_GATE}`) continue;
    for (const match of rule.body.matchAll(/(--[\w-]+)\s*:\s*([^;]+)/g)) values.set(match[1], match[2].trim());
  }
  const read = (name: string, depth = 0): string => {
    const value = values.get(name);
    if (!value) throw new Error(`No dark token ${name}`);
    const alias = /^var\((--[\w-]+)\)$/.exec(value);
    return alias && depth < 5 ? read(alias[1], depth + 1) : value;
  };
  return (name) => read(name);
}

function luminance(hex: string): number {
  const digits = /^#([0-9a-f]{6})$/i.exec(hex.trim());
  if (!digits) throw new Error(`Not a six-digit hex colour: ${hex}`);
  const channel = (index: number) => {
    const value = parseInt(digits[1].slice(index, index + 2), 16) / 255;
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(2) + 0.0722 * channel(4);
}

function contrast(first: string, second: string): number {
  const a = luminance(first);
  const b = luminance(second);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

/** A fixed light fill: white, or a hex colour that is light enough to need dark text. */
function fixedLightBackground(body: string): boolean {
  const match = /(?:^|[;\s])background(?:-color)?\s*:\s*(white|#[0-9a-f]{3,8})\b/i.exec(body);
  if (!match) return false;
  if (match[1].toLowerCase() === "white") return true;
  let hex = match[1].slice(1);
  if (hex.length === 3 || hex.length === 4) hex = [...hex.slice(0, 3)].map((digit) => digit + digit).join("");
  return luminance(`#${hex.slice(0, 6)}`) > 0.6;
}

describe("dark theme: hover, focus and active states stay readable (FEAT-116 item 20)", () => {
  it("keeps the School overview shortcut card on a dark surface on hover and keyboard focus", async () => {
    const fs = await disk();
    const token = darkTokens(fs.readFileSync("src/shared/styles/tokens.css", "utf8"));
    const rule = findRule(
      parseRules(fs.readFileSync(`${MANAGER_STYLES}/manager-dark.css`, "utf8")),
      ".school-manager-overview-card:is(:hover, :focus-visible)",
    );
    expect(rule.selector).toContain('[data-portal="school-be1"]');
    expect(rule.selector).toContain(DARK_GATE);
    expect(rule.body).toContain("background: var(--s2l-ui-row-hover)");
    // A token only: a fixed colour here is what broke the card in the first place.
    expect(rule.body).not.toMatch(/#[0-9a-f]{3,8}\b|\bwhite\b/i);
    const surface = token("--s2l-ui-row-hover");
    // Title, description, and the action link with its arrow.
    for (const text of ["--s2l-ui-ink", "--s2l-ui-ink-soft", "--s2l-ui-primary-hover"]) {
      expect(contrast(token(text), surface), text).toBeGreaterThanOrEqual(AA);
    }
  });

  it("gates every Manager dark rule by the dark theme of the Manager portal", async () => {
    const fs = await disk();
    const rules = parseRules(fs.readFileSync(`${MANAGER_STYLES}/manager-dark.css`, "utf8"));
    expect(rules.length).toBeGreaterThan(30);
    for (const rule of rules) {
      for (const part of selectorParts(rule.selector)) {
        expect(part.startsWith(`html[data-portal="school-be1"]${DARK_GATE} `), part).toBe(true);
      }
    }
  });

  it("gives every Manager state rule with a fixed light background a dark counterpart", async () => {
    const fs = await disk();
    const darkRules = [
      ...parseRules(fs.readFileSync(`${MANAGER_STYLES}/manager-dark.css`, "utf8")),
      ...parseRules(fs.readFileSync("src/shared/theme/dark-theme.css", "utf8")),
    ].filter((rule) => rule.selector.includes(DARK_GATE) && /background(-color)?\s*:/.test(rule.body));
    const files = fs.readdirSync(MANAGER_STYLES).filter((name) => name.endsWith(".css") && name !== "manager-dark.css");
    expect(files.length).toBeGreaterThan(5);
    const uncovered: string[] = [];
    let checked = 0;
    for (const file of files) {
      for (const rule of parseRules(fs.readFileSync(`${MANAGER_STYLES}/${file}`, "utf8"))) {
        if (rule.selector.includes(DARK_GATE) || !fixedLightBackground(rule.body)) continue;
        for (const part of selectorParts(rule.selector)) {
          const state = STATE.exec(part);
          if (!state) continue;
          const classes = part.slice(0, state.index).match(/\.[\w-]+/g);
          if (!classes) continue;
          checked += 1;
          const subject = classes[classes.length - 1];
          const covered = darkRules.some((dark) =>
            selectorParts(dark.selector).some((darkPart) => darkPart.includes(subject) && darkPart.includes(`:${state[1]}`)),
          );
          if (!covered) uncovered.push(`${file}: ${part}`);
        }
      }
    }
    // The overview card, the account menu action, the section tabs, the feedback thread, the class choice.
    expect(checked).toBeGreaterThanOrEqual(5);
    expect(uncovered).toEqual([]);
  });

  it("keeps a readable label on filled buttons in every dark state", async () => {
    const fs = await disk();
    const token = darkTokens(fs.readFileSync("src/shared/styles/tokens.css", "utf8"));
    const rules = parseRules(fs.readFileSync("src/shared/theme/dark-theme.css", "utf8"));

    // Primary: in dark, --s2l-ui-primary-hover is a light text colour, so the hover fill is the gradient.
    const primary = findRule(rules, ".s2l-ui-button.bg-primary:hover:not(:disabled)");
    expect(primary.body).toBe("background: var(--s2l-ui-primary-hover-gradient);");
    const hoverParts = selectorParts(primary.selector);
    for (const expected of [
      ".s2l-ui-button.bg-primary:hover:not(:disabled)",
      ".s2l-button.is-primary:hover:not(:disabled)",
      ".s2l-session-limit-continue:hover",
      ".s2l-route-not-found-action:hover",
      ".s2l-access-action:hover",
    ]) {
      expect(hoverParts.some((part) => part.endsWith(expected)), expected).toBe(true);
    }
    for (const part of hoverParts) expect(part.startsWith(`html${DARK_GATE}${DARK_GATE}`), part).toBe(true);
    const stops = token("--s2l-ui-primary-hover-gradient").match(/#[0-9a-f]{6}/gi) ?? [];
    expect(stops.length).toBeGreaterThanOrEqual(2);
    for (const stop of stops) expect(contrast(token("--s2l-ui-on-primary"), stop), stop).toBeGreaterThanOrEqual(AA);

    // The shared .tw-btn hover is !important in components.css, so the dark one must be as well.
    const twButton = findRule(rules, ".tw-btn:not(.is-ghost):not(.is-amber):not(.is-danger):hover:not(:disabled)");
    expect(twButton.selector.startsWith(`html${DARK_GATE}${DARK_GATE}`)).toBe(true);
    expect(twButton.body).toBe("background: var(--s2l-ui-primary-hover-gradient) !important;");

    // Danger: the dark danger fill and the Platform hover fill are light, so the label is dark.
    const danger = findRule(rules, ".s2l-ui-button.bg-danger-base:not(:disabled)");
    expect(danger.body).toBe("color: var(--s2l-ui-coral-50);");
    const dangerParts = selectorParts(danger.selector);
    for (const part of dangerParts) expect(part.startsWith(`html${DARK_GATE}${DARK_GATE}`), part).toBe(true);
    // [data-portal] lifts the hover above the Platform admin hover rule, which loads later.
    expect(dangerParts.some((part) => part.includes("[data-portal] .s2l-ui-button.bg-danger-base:hover:not(:disabled)"))).toBe(true);
    for (const fill of ["--s2l-ui-danger-base", "--s2l-ui-coral-800"]) {
      expect(contrast(token("--s2l-ui-coral-50"), token(fill)), fill).toBeGreaterThanOrEqual(AA);
    }
  });

  it("keeps icons, the selected chart range and the quota badge readable in the dark theme", async () => {
    const fs = await disk();
    const token = darkTokens(fs.readFileSync("src/shared/styles/tokens.css", "utf8"));
    const rules = parseRules(fs.readFileSync("src/shared/theme/dark-theme.css", "utf8"));

    const icons = findRule(rules, ".s2l-nav-ai-status.is-pending");
    expect(icons.selector).toContain(".s2l-record-list a:hover > svg");
    expect(icons.body).toBe("color: var(--s2l-ui-primary-hover);");
    for (const surface of ["--s2l-ui-cream", "--s2l-ui-paper", "--s2l-ui-paper-muted"]) {
      expect(contrast(token("--s2l-ui-primary-hover"), token(surface)), surface).toBeGreaterThanOrEqual(AA);
    }

    const range = findRule(rules, '.pa-dashboard-range-picker button[aria-pressed="true"]');
    expect(range.selector.startsWith(`html${DARK_GATE}${DARK_GATE}[data-portal="platform"]`)).toBe(true);
    expect(range.body).toBe("color: var(--s2l-ui-primary-ink);");

    // Platform rest states: the primary fill as a text colour, and the page surface as a label on it.
    const neutral = findRule(rules, ".pa-email-environment-item dd.is-neutral");
    expect(neutral.selector.startsWith(`html${DARK_GATE}${DARK_GATE}[data-portal="platform"]`)).toBe(true);
    expect(neutral.body).toBe("color: var(--s2l-ui-primary-hover);");
    const avatar = findRule(rules, '[data-account-role="platform_admin"] .accounts-avatar');
    expect(avatar.selector.startsWith(`html${DARK_GATE}${DARK_GATE}[data-portal="platform"]`)).toBe(true);
    expect(avatar.body).toBe("color: var(--s2l-ui-on-primary);");
    expect(contrast(token("--s2l-ui-on-primary"), token("--s2l-ui-primary"))).toBeGreaterThanOrEqual(AA);

    const badge = findRule(
      parseRules(fs.readFileSync(`${MANAGER_STYLES}/manager-dark.css`, "utf8")),
      ".manager-quota-product-top > span.is-monthly",
    );
    expect(badge.body).toBe("color: var(--s2l-ui-butter-ink);");
    expect(contrast(token("--s2l-ui-butter-ink"), token("--s2l-ui-butter-soft"))).toBeGreaterThanOrEqual(AA);
  });
});
