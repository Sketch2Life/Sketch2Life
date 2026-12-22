/// <reference types="node" />
import { join } from "node:path";
import { readdirSync, readFileSync } from "node:fs";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { EditorShell } from "../EditorShell";
import { CanvasSlideEditor } from "../CanvasSlideEditor";
import { Filmstrip } from "../Filmstrip";
import { MiniBar } from "../SelectionBar";

vi.mock("react-konva", async () => import("../__mocks__/react-konva"));
afterEach(cleanup);

it("exposes stable hooks for the editor chrome", () => {
  const slide = { position: 0, body_text: "", media: null, media_state: null, slide_id: "one", title: "Trang", layout: "FREE" as const, blocks: [] };
  const noop = () => {};
  render(
    <EditorShell title="Bài vẽ" saving={false} dirty={false} onClose={noop}
      onSave={async () => true} onPresent={noop}
      filmstrip={<Filmstrip slides={[slide]} selectedId="one" occurrenceId="o"
        onSelect={noop} onAdd={noop} onMove={noop} onDuplicate={noop} onDelete={noop} onRename={noop} />}>
      <CanvasSlideEditor slide={slide} occurrenceId="o" onChange={noop} />
      <MiniBar locked={false} onDuplicate={noop} onToggleLock={noop} onDelete={noop} />
    </EditorShell>,
  );
  for (const id of ["shell", "topbar", "filmstrip", "filmstrip-tile-one", "ctxbar", "minibar", "stage-dropzone", "zoom", "notice"]) {
    expect(screen.getByTestId(`editor-${id}`)).toBeTruthy();
  }
});

it("keeps private chrome classes out of test selectors", () => {
  const root = "src/modules/teacher";
  const prefixes = ["esh", "sce", "cvs", "fst", "studio", "ed"];
  const selector = new RegExp(`\\.(?:${prefixes.join("|")})[-\\w]*`);
  const offenders = readdirSync(root, { recursive: true, encoding: "utf8" }).filter((file) =>
    /\.test\.[tj]sx?$/.test(file) && !file.endsWith("chromeHooks.test.tsx") &&
    readFileSync(join(root, file), "utf8").split("\n").some((line) =>
      /querySelector|\.closest|toHaveClass/.test(line) && selector.test(line)));
  expect(offenders).toEqual([]);
});
