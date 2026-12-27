import { afterEach, describe, expect, it, vi } from "vitest";
import { resetThumbnailQueueForTests, thumbnailQueue } from "../thumbnailQueue";

afterEach(() => { resetThumbnailQueueForTests(); vi.unstubAllGlobals(); });

const deferred = () => {
  let resolve: () => void = () => {};
  const promise = new Promise<void>((r) => { resolve = r; });
  return { promise, resolve };
};
const settle = () => new Promise((r) => setTimeout(r, 40));

describe("thumbnailQueue", () => {
  it("runs one render at a time, in order", async () => {
    const order: string[] = [];
    const first = deferred();
    let running = 0;
    let peak = 0;
    const task = (name: string, wait?: Promise<void>) => ({
      run: async () => { running += 1; peak = Math.max(peak, running); order.push(name); await wait; running -= 1; },
    });
    thumbnailQueue.enqueue(task("a", first.promise));
    thumbnailQueue.enqueue(task("b"));
    thumbnailQueue.enqueue(task("c"));
    await settle();
    expect(order).toEqual(["a"]);
    first.resolve();
    await vi.waitFor(() => expect(order).toEqual(["a", "b", "c"]));
    expect(peak).toBe(1);
  });

  it("serves the active slide first", async () => {
    const order: string[] = [];
    thumbnailQueue.enqueue({ run: () => { order.push("other-1"); } });
    thumbnailQueue.enqueue({ run: () => { order.push("other-2"); } });
    thumbnailQueue.enqueue({ run: () => { order.push("active"); }, priority: true });
    await vi.waitFor(() => expect(order).toHaveLength(3));
    expect(order[0]).toBe("active");
  });

  it("a cancelled task never runs, and a failing task does not stop the queue", async () => {
    const order: string[] = [];
    const cancel = thumbnailQueue.enqueue({ run: () => { order.push("cancelled"); } });
    thumbnailQueue.enqueue({ run: () => { throw new Error("boom"); } });
    thumbnailQueue.enqueue({ run: () => { order.push("after"); } });
    cancel();
    await vi.waitFor(() => expect(order).toEqual(["after"]));
  });

  it("uses requestIdleCallback when the browser has it", async () => {
    const idle = vi.fn((cb: () => void) => { setTimeout(cb, 0); return 1; });
    vi.stubGlobal("requestIdleCallback", idle);
    const run = vi.fn();
    thumbnailQueue.enqueue({ run });
    await vi.waitFor(() => expect(run).toHaveBeenCalledTimes(1));
    expect(idle).toHaveBeenCalled();
  });
});
