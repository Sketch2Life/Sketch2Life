import { describe, expect, it } from "vitest";

// Vitest blanks imported CSS and jsdom applies no cascade, so the stylesheets are read from disk
// and the colour pairs are computed from the dark tokens. Paths are relative to apps/web.
type Disk = { readFileSync(path: string, encoding: string): string; readdirSync(path: string, options?: { recursive: boolean }): string[] };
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

function exactRule(rules: Rule[], selector: string): Rule {
  const found = rules.find((rule) => rule.selector === selector);
  if (!found) throw new Error(`No rule with the selector ${selector}`);
  return found;
}

/** One selector for each choice inside :is(...), so the most specific choice can be taken. */
function isChoices(selector: string): string[] {
  const start = selector.indexOf(":is(");
  if (start < 0) return [selector];
  let end = start + 4;
  for (let depth = 1; depth > 0; end += 1) depth += selector[end] === "(" ? 1 : selector[end] === ")" ? -1 : 0;
  return selectorParts(selector.slice(start + 4, end - 1))
    .flatMap((choice) => isChoices(selector.slice(0, start) + choice + selector.slice(end)));
}

/** [attributes + classes + pseudo-classes, elements] of a selector that has no id, :where() or :has(). */
function specificity(selector: string): [number, number] {
  if (/#|:(where|has)\(/.test(selector)) throw new Error(`Unsupported selector: ${selector}`);
  if (selector.includes(":is(")) {
    return isChoices(selector).map(specificity).reduce((best, next) => (next[0] > best[0] || (next[0] === best[0] && next[1] > best[1]) ? next : best));
  }
  const count = (text: string, pattern: RegExp) => (text.match(pattern) ?? []).length;
  const withoutAttributes = selector.replace(/\[[^\]]*\]/g, "");
  const withoutClasses = withoutAttributes.replace(/\.[\w-]+/g, "");
  const pseudoClasses = count(withoutClasses, /:(?!not\()[\w-]+/g);
  const elements = count(withoutClasses.replace(/:[\w-]+/g, ""), /[a-z][\w-]*/gi);
  return [count(selector, /\[[^\]]*\]/g) + count(withoutAttributes, /\.[\w-]+/g) + pseudoClasses, elements];
}

function outranks(winner: string, loser: string): boolean {
  const [winnerClasses, winnerElements] = specificity(winner);
  const [loserClasses, loserElements] = specificity(loser);
  return winnerClasses > loserClasses || (winnerClasses === loserClasses && winnerElements > loserElements);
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

/** Dark values. A token that the dark block leaves alone keeps its :root alias, which resolves to dark values. */
function darkTokens(tokensCss: string): (name: string) => string {
  const root = new Map<string, string>();
  const dark = new Map<string, string>();
  for (const rule of parseRules(tokensCss)) {
    const values = rule.selector === `html${DARK_GATE}` ? dark : rule.selector === ":root" ? root : null;
    if (!values) continue;
    for (const match of rule.body.matchAll(/(--[\w-]+)\s*:\s*([^;]+)/g)) values.set(match[1], match[2].trim());
  }
  const read = (name: string, depth = 0): string => {
    const value = dark.get(name) ?? root.get(name);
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

  it("keeps the inbox link that opens a notice readable on read and unread rows", async () => {
    const fs = await disk();
    const token = darkTokens(fs.readFileSync("src/shared/styles/tokens.css", "utf8"));
    const inbox = parseRules(fs.readFileSync("src/shared/notifications/InboxPage.css", "utf8"));
    // The light rule uses the primary fill, which stays a mid violet in the dark theme.
    const light = exactRule(inbox, ".s2l-inbox .s2l-inbox-open");
    expect(light.body).toContain("color: var(--s2l-ui-primary,");
    expect(exactRule(inbox, '.s2l-inbox .s2l-inbox-row[data-unread="true"]').body).toContain("background: var(--s2l-ui-primary-soft,");

    const dark = findRule(parseRules(fs.readFileSync("src/shared/theme/dark-theme.css", "utf8")), ".s2l-inbox-open");
    expect(dark.selector).toBe(`html${DARK_GATE}${DARK_GATE} .s2l-inbox .s2l-inbox-open`);
    expect(dark.body).toBe("color: var(--s2l-ui-link);");
    expect(outranks(dark.selector, light.selector)).toBe(true);
    // An unread row and a read row of the list card.
    for (const surface of ["--s2l-ui-primary-soft", "--s2l-ui-paper"]) {
      expect(contrast(token("--s2l-ui-link"), token(surface)), surface).toBeGreaterThanOrEqual(AA);
    }
  });

  it("keeps the light danger ink on the soft-filled class archive button", async () => {
    const fs = await disk();
    const token = darkTokens(fs.readFileSync("src/shared/styles/tokens.css", "utf8"));
    const soft = findRule(
      parseRules(fs.readFileSync("src/modules/school-manager/styles/manager-business.css", "utf8")),
      ".manager-business-lifecycle .cozy-form-action-danger",
    );
    expect(soft.body).toContain("background: var(--s2l-ui-danger-soft);");
    // No !important there, so only specificity decides against the dark label of a filled danger button.
    expect(soft.body).not.toContain("!important");

    const fix = findRule(
      parseRules(fs.readFileSync(`${MANAGER_STYLES}/manager-dark.css`, "utf8")),
      ".manager-business-lifecycle .s2l-ui-button.bg-danger-base.cozy-form-action-danger",
    );
    expect(fix.body).toBe("color: var(--s2l-ui-danger-ink);");
    expect(contrast(token("--s2l-ui-danger-ink"), token("--s2l-ui-danger-soft"))).toBeGreaterThanOrEqual(AA);

    const label = findRule(parseRules(fs.readFileSync("src/shared/theme/dark-theme.css", "utf8")), ".s2l-ui-button.bg-danger-base:not(:disabled)");
    const fixParts = selectorParts(fix.selector);
    const labelParts = selectorParts(label.selector);
    expect(labelParts).toHaveLength(2);
    for (const labelPart of labelParts) {
      const hover = labelPart.includes(":hover");
      const mine = fixParts.find((part) => part.includes(":hover") === hover);
      expect(mine !== undefined && outranks(mine, labelPart), labelPart).toBe(true);
    }
  });

  it("gives every restyled danger button of the Manager and Teacher portals a dark text colour", async () => {
    const fs = await disk();
    const filesUnder = (folder: string, extension: string) =>
      fs.readdirSync(folder, { recursive: true }).map((name) => `${folder}/${name.replaceAll("\\", "/")}`)
        .filter((name) => name.endsWith(extension) && !name.includes("__tests__"));
    const portals = ["src/modules/school-manager", "src/modules/teacher"];

    // Classes that a page puts on <Button variant="danger">.
    const classes = new Set<string>();
    for (const file of portals.flatMap((folder) => filesUnder(folder, ".tsx"))) {
      const source = fs.readFileSync(file, "utf8");
      for (const match of source.matchAll(/variant="danger"/g)) {
        const start = source.lastIndexOf("<Button", match.index);
        const end = source.indexOf(">", match.index);
        const className = /className="([^"]+)"/.exec(source.slice(start, source.indexOf("</Button>", end)));
        for (const name of className?.[1].split(/\s+/) ?? []) classes.add(name);
      }
    }
    expect([...classes].sort()).toEqual(["cozy-form-action-danger", "tp-quiet-danger"]);

    const rules = [...portals.flatMap((folder) => filesUnder(folder, ".css")), "src/shared/styles/components.css", "src/shared/theme/dark-theme.css"]
      .flatMap((file) => parseRules(fs.readFileSync(file, "utf8")).map((rule) => ({ ...rule, file })));
    const uncovered: string[] = [];
    let restyled = 0;
    for (const name of classes) {
      const named = rules.filter((rule) => new RegExp(`\\.${name}(?![\\w-])`).test(rule.selector));
      const darkText = named.some((rule) => rule.selector.includes(DARK_GATE) && /(^|[;\s])color\s*:/.test(rule.body));
      const forcedText = named.some((rule) => /(^|[;\s])color\s*:[^;]*!important/.test(rule.body));
      for (const rule of named) {
        // A new fill under the dark label that dark-theme.css gives a filled danger button.
        if (rule.selector.includes(DARK_GATE) || !/(^|[;\s])background(-color)?\s*:/.test(rule.body)) continue;
        restyled += 1;
        if (!darkText && !forcedText) uncovered.push(`${rule.file}: ${rule.selector}`);
      }
    }
    expect(restyled).toBeGreaterThanOrEqual(4);
    expect(uncovered).toEqual([]);
  });

  it("keeps the Manager helper lines readable on the dark page and card surfaces", async () => {
    const fs = await disk();
    const token = darkTokens(fs.readFileSync("src/shared/styles/tokens.css", "utf8"));
    const rule = findRule(parseRules(fs.readFileSync(`${MANAGER_STYLES}/manager-dark.css`, "utf8")), ".manager-review-summary");
    expect(selectorParts(rule.selector).map((part) => part.replace(`html[data-portal="school-be1"]${DARK_GATE} `, ""))).toEqual([
      ".manager-review-summary",
      ".manager-class-detail-empty p",
    ]);
    expect(rule.body).toBe("color: var(--s2l-ui-ink-soft);");
    for (const surface of ["--s2l-ui-cream", "--s2l-ui-paper"]) {
      expect(contrast(token("--s2l-ui-ink-soft"), token(surface)), surface).toBeGreaterThanOrEqual(AA);
    }
  });
});

describe("header inbox bell: one boxed button in the Manager and Teacher portals", () => {
  const TEACHER_SHEET = "src/modules/teacher/styles/teacher-workspace.css";
  const MANAGER_SHEET = `${MANAGER_STYLES}/manager-elevation.css`;
  const DARK_SHEET = "src/shared/theme/dark-theme.css";

  it("gives the Teacher bell the Manager box and badge corner", async () => {
    const fs = await disk();
    const teacher = parseRules(fs.readFileSync(TEACHER_SHEET, "utf8"));
    const manager = parseRules(fs.readFileSync(MANAGER_SHEET, "utf8"));
    const box = exactRule(teacher, 'html[data-portal="teacher"] .s2l-manager-inbox');
    expect(box.body).toBe(exactRule(manager, 'html[data-portal="school-be1"] .s2l-manager-inbox').body);
    for (const declaration of [
      "display: inline-flex;", "align-items: center;", "justify-content: center;", "position: relative;",
      "min-width: 44px;", "min-height: 44px;", "border: 1px solid #e4d8f5;", "border-radius: 14px;", "background: white;", "color: #6024bc;",
    ]) {
      expect(box.body, declaration).toContain(declaration);
    }
    const badge = exactRule(teacher, 'html[data-portal="teacher"] .s2l-manager-inbox .s2l-nav-unread');
    expect(badge.body).toBe("position: absolute; top: -6px; right: -6px;");
    expect(badge.body).toBe(exactRule(manager, 'html[data-portal="school-be1"] .s2l-manager-inbox .s2l-nav-unread').body);
  });

  it("keeps the shared focus ring on the Teacher bell, with the offset of the Manager bell", async () => {
    const fs = await disk();
    const base = parseRules(fs.readFileSync("src/shared/styles/base.css", "utf8"));
    // The ring and its colour come from base.css for every portal; the colour is !important there.
    expect(exactRule(base, "html[data-portal] :focus-visible").body).toBe("outline: 3px solid var(--s2l-ui-focus); outline-offset: 2px;");
    const shellRing = findRule(base, ".s2l-app-shell :is(button, input, select, textarea, a, summary):focus-visible");
    expect(shellRing.body).toBe("outline: 3px solid var(--s2l-ui-focus); outline-offset: 2px;");

    const offset = findRule(parseRules(fs.readFileSync(TEACHER_SHEET, "utf8")), ".s2l-manager-inbox:focus-visible");
    expect(offset.selector.startsWith('html[data-portal="teacher"] ')).toBe(true);
    expect(offset.body).toBe("outline-offset: 3px;");
    expect(outranks(offset.selector, shellRing.selector)).toBe(true);
    expect(findRule(parseRules(fs.readFileSync(MANAGER_SHEET, "utf8")), ".s2l-manager-inbox):focus-visible").body).toContain("outline-offset: 3px;");
  });

  it("styles the bell only in stylesheets that the app imports", async () => {
    const fs = await disk();
    const sheets = fs.readdirSync("src", { recursive: true })
      .map((name) => `src/${name.replaceAll("\\", "/")}`)
      .filter((name) => name.endsWith(".css") && fs.readFileSync(name, "utf8").includes(".s2l-manager-inbox"));
    expect(sheets.sort()).toEqual([MANAGER_SHEET, TEACHER_SHEET, DARK_SHEET, "src/modules/teacher/styles/teacher-cozy.css"].sort());
    expect(fs.readFileSync("src/modules/teacher/App.tsx", "utf8")).toContain('import "./styles/teacher-workspace.css";');
    expect(fs.readFileSync("src/modules/school-manager/be1/App.tsx", "utf8")).toContain('import "./styles/manager-elevation.css";');
    expect(fs.readFileSync("src/main.tsx", "utf8")).toContain('import "./shared/theme/dark-theme.css";');
  });

  it("gives the bell a dark surface in both portals", async () => {
    const fs = await disk();
    const token = darkTokens(fs.readFileSync("src/shared/styles/tokens.css", "utf8"));
    const rule = findRule(parseRules(fs.readFileSync(DARK_SHEET, "utf8")), ".s2l-manager-inbox");
    expect(rule.selector).toBe(`html${DARK_GATE}${DARK_GATE}:is([data-portal="school-be1"], [data-portal="teacher"]) .s2l-manager-inbox`);
    expect(rule.body).toBe("border-color: var(--s2l-ui-rule); background: var(--s2l-ui-paper); color: var(--s2l-ui-primary-hover);");
    expect(contrast(token("--s2l-ui-primary-hover"), token("--s2l-ui-paper"))).toBeGreaterThanOrEqual(AA);
    for (const portal of ["school-be1", "teacher"]) {
      expect(outranks(rule.selector, `html[data-portal="${portal}"] .s2l-manager-inbox`), portal).toBe(true);
    }
  });
});
