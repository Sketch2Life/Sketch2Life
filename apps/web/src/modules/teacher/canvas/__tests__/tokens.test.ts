/// <reference types="node" />
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const read = (name: string) => readFileSync(`src/modules/teacher/canvas/${name}.css`, "utf8");
const colors = ["bg", "surface", "surface-2", "line", "text", "muted", "accent", "accent-hover", "accent-soft", "focus", "danger", "warn", "ok", "selection"];
const sizes = { "r-1": "6px", "r-2": "8px", "r-3": "12px", "r-pill": "999px", "s-1": "4px", "s-2": "8px", "s-3": "12px", "s-4": "16px", "s-5": "24px", "s-6": "32px", "fs-s": "12px", "fs-m": "14px", "fs-l": "16px", hit: "40px", "hit-s": "36px", dur: "140ms" };

describe("editor chrome tokens", () => {
  it("defines every token and uses the declared radius scale", () => {
    const tokens = read("editorTokens");
    for (const name of [...colors, "sh-1", "sh-2", "sh-3", "ease"]) expect(tokens).toContain(`--ed-${name}:`);
    for (const [name, value] of Object.entries(sizes)) expect(tokens).toMatch(new RegExp(`--ed-${name}:\\s*${value}\\s*;`));
    expect(read("editor-chrome")).not.toMatch(/border-(?:[\w-]+-)?radius:\s*[^;}]*\dpx/);
  });

  it("restates every light colour for the portal", () => {
    const portal = read("editorTokens").match(/html\[data-portal\] \.ed-root\s*\{([^}]+)\}/)?.[1];
    for (const name of colors) expect(portal).toContain(`--ed-${name}:`);
  });

  it("uses token colours, accessible focus and reduced motion", () => {
    const css = read("editor-chrome");
    expect(css).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(css).toMatch(/:focus-visible[^{}]*\{[^}]*var\(--ed-focus\)/);
    expect(css).toMatch(/prefers-reduced-motion:\s*reduce[\s\S]*transition-duration:\s*0(?:ms|s)[\s\S]*animation-duration:\s*0(?:ms|s)/);
  });

  it("keeps panel scrolling by finger: items only pan vertically, never touch-action: none", () => {
    const css = read("editor-chrome");
    expect(css).toMatch(/(?:^|\n)\.ed-library-item\s*\{[^}]*touch-action:\s*pan-y/);
    expect(css).not.toMatch(/\.ed-library-item[^{]*\{[^}]*touch-action:\s*none/);
  });
});
