import { describe, expect, it } from "vitest";
import { placeMini } from "../miniPlace";

const room = { left: 0, top: 0, right: 1000, bottom: 600 };
const size = { w: 170, h: 46 };
const box = { left: 400, top: 250, right: 600, bottom: 300 };

describe("mini bar placement", () => {
  it("sits above when nothing is there", () => {
    expect(placeMini(box, [], room, size)).toEqual({ left: 500, top: 250 - 56 - 46 - 10 });
  });
  it("goes below when a neighbour is above, and beside when both are taken", () => {
    const above = { left: 380, top: 130, right: 620, bottom: 240 };
    const below = { left: 380, top: 305, right: 620, bottom: 420 };
    expect(placeMini(box, [above], room, size)).toEqual({ left: 500, top: 310 });
    expect(placeMini(box, [above, below], room, size)).toEqual({ left: 695, top: 250 });
  });
  it("stays inside the visible room", () => {
    const top = { left: 0, top: 0, right: 60, bottom: 40 };
    expect(placeMini(top, [], room, size)).toEqual({ left: 85, top: 50 });
  });
});
