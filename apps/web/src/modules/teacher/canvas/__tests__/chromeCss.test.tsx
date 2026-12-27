/// <reference types="node" />
import { readFileSync } from "node:fs";
import { act, cleanup, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const registry = vi.hoisted(() => ({ props: {} as Record<string, Record<string, unknown>> }));
vi.mock("react-konva", () => {
  const node = (kind: string) => {
    const Node = ({ children, ...props }: Record<string, unknown> & { children?: ReactNode }) => {
      if (typeof props.id === "string") registry.props[props.id] = props;
      return <div data-konva={kind}>{children}</div>;
    };
    return Node;
  };
  return Object.fromEntries(["Stage", "Layer", "Group", "Rect", "Ellipse", "Line", "Arrow", "Star", "RegularPolygon", "Text", "Image", "Transformer"].map((k) => [k, node(k)]));
});
vi.mock("../useCanvasImage", () => ({ useCanvasImage: () => null, preloadCanvasImages: vi.fn(async () => {}) }));
vi.mock("../../../../shared/api/teacherPresentationApi", () => ({ teacherPresentationApi: { guideSlideSubjects: async () => [] } }));

import { AddPanel } from "../AddPanel";
import { CanvasSlideEditor } from "../CanvasSlideEditor";
import { Filmstrip } from "../Filmstrip";
import { TopBar } from "../TopBar";
import { newShape, newText } from "../canvasModel";
import type { CanvasBlock } from "../canvasTypes";

const css = (name: string) => readFileSync(`src/modules/teacher/canvas/${name}.css`, "utf8");
const chrome = css("editor-chrome");
const tokens = css("editorTokens");

afterEach(cleanup);

describe("focus ring", () => {
  it("one rule gives every interactive element under .ed-root a visible --ed-focus ring, also inside the dark portal", () => {
    const rule = (selector: string) => chrome.match(new RegExp(`${selector.replace(/[[\]().]/g, "\\$&")}\\s*\\{([^}]*)\\}`))?.[1] ?? "";
    for (const prefix of [".ed-root", "html[data-portal] .ed-root"]) {
      expect(chrome).toContain(`${prefix} :is(button, a[href], input, textarea, select, [tabindex]):focus-visible`);
    }
    const body = chrome.match(/html\[data-portal\] \.ed-root :is\([^)]*\):focus-visible\s*\{([^}]*)\}/)?.[1] ?? rule("");
    expect(body).toMatch(/outline:\s*2px solid var\(--ed-focus\)/);
    expect(body).toMatch(/outline-offset:\s*2px/);
  });

  it("no author rule switches the outline off on a focus-visible control", () => {
    const rules = Array.from(chrome.matchAll(/([^{}]+)\{([^}]*)\}/g));
    const offenders = rules.filter(([, selector, body]) => /:focus-visible/.test(selector) && /outline:\s*(?:none|0)/.test(body)).map(([, selector]) => selector.trim());
    expect(offenders).toEqual([]);
  });

  it("every interactive control of the rendered chrome resolves --ed-focus (it sits under the token root) and has no positive tab index", () => {
    const sheet = document.createElement("style");
    sheet.textContent = tokens;
    document.head.append(sheet);
    const strip = [{ slide_id: "s1", position: 1, title: "A", body_text: "", media: null, media_state: null }];
    render(<>
      <TopBar title="Bài" onClose={() => {}} saving={false} dirty onSave={() => {}} onPresent={() => {}} onUndo={() => {}} onRedo={() => {}} canUndo canRedo />
      <AddPanel tab="elements" onTab={() => {}} open onToggle={() => {}} occurrenceId="o" canAdd onAddItem={() => {}} onAddSlideCard={() => {}} />
      <Filmstrip slides={strip} selectedId="s1" occurrenceId="o" onSelect={() => {}} onAdd={() => {}} onDuplicate={() => {}} onDelete={() => {}} onMove={() => {}} onRename={() => {}} />
    </>);
    const controls = Array.from(document.querySelectorAll("button, input, select, textarea, a[href], [tabindex]"));
    expect(controls.length).toBeGreaterThan(10);
    for (const control of controls) {
      if (control.closest("[data-testid=editor-topbar]")) continue; // mounted bare here; the shell root is covered by its own tests
      expect(getComputedStyle(control).getPropertyValue("--ed-focus").trim(), control.outerHTML.slice(0, 80)).toBe("#7134d8");
      expect(Number(control.getAttribute("tabindex") ?? 0)).toBeLessThanOrEqual(0);
    }
    sheet.remove();
  });
});

describe("motion", () => {
  it("keeps every chrome transition and animation at or under 160ms", () => {
    const durations = Array.from(chrome.matchAll(/(?:transition|animation)(?:-duration)?:\s*([^;}]+)/g)).flatMap(([, value]) => Array.from(value.matchAll(/(\d+(?:\.\d+)?)(ms|s)\b/g)).map(([, n, unit]) => (unit === "s" ? Number(n) * 1000 : Number(n))));
    const tokenDur = Number(tokens.match(/--ed-dur:\s*(\d+)ms/)?.[1]);
    expect(tokenDur).toBeLessThanOrEqual(160);
    expect(durations.every((ms) => ms <= 160), durations.join(",")).toBe(true);
  });

  it("turns every transition, animation, delay and smooth scroll off under prefers-reduced-motion, whatever the selector weight", () => {
    const block = chrome.match(/@media \(prefers-reduced-motion: reduce\)\s*\{([\s\S]*?\n)\}/)?.[1] ?? "";
    expect(block).toContain(".ed-root, .ed-root *, .ed-root *::before, .ed-root *::after");
    for (const property of ["transition-duration", "transition-delay", "animation-duration", "animation-delay"]) expect(block).toMatch(new RegExp(`${property}:\\s*0ms !important`));
    expect(block).toMatch(/scroll-behavior:\s*auto !important/);
    expect(chrome.indexOf("@media (prefers-reduced-motion: reduce)")).toBeGreaterThan(chrome.lastIndexOf("@keyframes"));
  });

  it("never animates a drag: the ghost and the library item have no transition", () => {
    const rules = Array.from(chrome.matchAll(/([^{}]+)\{([^}]*)\}/g)).filter(([, selector]) => /\.ed-ghost|\.ed-library-item\[data-dragging\]/.test(selector));
    expect(rules.length).toBeGreaterThan(0);
    for (const [, selector, body] of rules) expect(body, selector).not.toMatch(/transition|animation/);
  });
});

describe("portal tokens", () => {
  /** The teacher portal washes buttons and fields with `color: inherit` under a dark page; the editor must stay light. */
  const PORTAL = "html[data-portal] button, html[data-portal] input, html[data-portal] select, html[data-portal] textarea { color: inherit; background: transparent; }\nhtml[data-portal] { color: #f0f0f0; background: #101418; --ed-text: #ffffff; --ed-surface: #101418; --ed-accent: #ffffff; }";
  let style: HTMLStyleElement;
  beforeEach(() => {
    registry.props = {};
    style = document.createElement("style");
    style.textContent = `${PORTAL}\n${tokens}\n${chrome.replace(/@import[^;]+;/, "")}`;
    document.head.append(style);
    document.documentElement.setAttribute("data-portal", "teacher");
  });
  afterEach(() => { cleanup(); style.remove(); document.documentElement.removeAttribute("data-portal"); });

  const effectiveColor = (el: Element) => {
    for (let node: Element | null = el; node; node = node.parentElement) {
      const value = getComputedStyle(node).color;
      if (value && value !== "inherit") return value;
    }
    return "";
  };

  it("resolves every colour token under .ed-root to its light value despite the dark portal", () => {
    render(<AddPanel tab="elements" onTab={() => {}} open onToggle={() => {}} occurrenceId="o" canAdd onAddItem={() => {}} onAddSlideCard={() => {}} />);
    const root = screen.getByTestId("editor-leftpanel");
    const light = tokens.match(/\.ed-root\s*\{([^}]+)\}/)![1];
    for (const name of ["bg", "surface", "surface-2", "line", "text", "muted", "accent", "accent-hover", "accent-soft", "focus", "danger", "warn", "ok", "selection"]) {
      const expected = light.match(new RegExp(`--ed-${name}:\\s*([^;]+);`))![1].trim();
      expect(getComputedStyle(root).getPropertyValue(`--ed-${name}`).trim(), name).toBe(expected);
    }
  });

  it("no button, field or select in the panel, bars and filmstrip ends up with the portal's washed-out inherited colour", () => {
    const text = { ...newText(), id: "t", x: 100, y: 100, w: 100, h: 100 };
    const shape = { ...newShape("RECT"), id: "s", x: 300, y: 100, w: 100, h: 100 };
    const canvas = { type: "CANVAS", background: "#FFFFFF", elements: [text, shape] } as CanvasBlock;
    const strip = [{ slide_id: "s1", position: 1, title: "A", body_text: "", media: null, media_state: null }];
    render(<>
      <AddPanel tab="elements" onTab={() => {}} open onToggle={() => {}} occurrenceId="o" canAdd onAddItem={() => {}} onAddSlideCard={() => {}} />
      <CanvasSlideEditor slide={{ slide_id: "s1", title: "A", layout: "FREE", blocks: [canvas] }} occurrenceId="o" layout="fill" showTitle onChange={() => {}} />
      <Filmstrip slides={strip} selectedId="s1" occurrenceId="o" onSelect={() => {}} onAdd={() => {}} onDuplicate={() => {}} onDelete={() => {}} onMove={() => {}} onRename={() => {}} />
    </>);
    act(() => (registry.props["hit:t"].onClick as (e: unknown) => void)({ evt: { shiftKey: false } }));
    const washed: string[] = [];
    for (const control of Array.from(document.querySelectorAll<HTMLElement>("button, input, select, textarea"))) {
      if (!getComputedStyle(control).getPropertyValue("--ed-text")) continue; // outside the chrome token root
      const color = effectiveColor(control);
      if (/f0f0f0|240, 240, 240/i.test(color)) washed.push(`${control.className || control.tagName}: ${color}`);
    }
    expect(washed).toEqual([]);
  });
});
