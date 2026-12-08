import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { parseTeacherSketchDeck, TeacherDeckPresentation, type TeacherSketchDeck } from "../TeacherDeckPresentation";

afterEach(cleanup);

function serverDeckWithSteps(
  stepCount: number,
  includeSecondSlide = false,
  placementForStep: (index: number) => string = (index) => `Position ${index + 1}`,
) {
  return {
    schema_version: "sketch2life.teacher-sketch-deck.v1",
    status: "DRAFT",
    aspect_ratio: "16:9",
    review_required: true,
    topic: "Cat",
    target_age_months: 48,
    slides: [
      {
        slide_index: 1,
        kind: "drawing_guide",
        title: "Draw a cat",
        activity_ref: null,
        bullets: [],
        steps: Array.from({ length: stepCount }, (_, index) => ({
          step_index: index + 1,
          instruction: "V\u1ebd b\u01b0\u1edbc " + (index + 1),
          placement: placementForStep(index),
        })),
        goal: [],
        materials: [],
        preparation: [],
        instructions: [],
        safety_notes: [],
      },
      ...(includeSecondSlide ? [{
        slide_index: 2,
        kind: "orientation",
        title: "Opening",
        activity_ref: null,
        bullets: [],
        steps: [],
        goal: [],
        materials: [],
        preparation: [],
        instructions: [],
        safety_notes: [],
      }] : []),
    ],
  };
}

function deckWithDrawing(source: "catalog" | "recipe" | "ai_draft" = "recipe"): TeacherSketchDeck {
  const parsed = parseTeacherSketchDeck(serverDeckWithSteps(4));
  if (!parsed) throw new Error("The four-step deck should parse");
  const whole = {
    viewbox: [0, 0, 100, 100] as const,
    source,
    sha256: "a".repeat(64),
  };
  return {
    ...parsed,
    slides: parsed.slides.map((slide) => ({
      ...slide,
      steps: slide.steps.map((step, index) => ({
        ...step,
        drawing: {
          ...whole,
          strokes: [{
            kind: "line" as const,
            x1: index * 10,
            y1: 0,
            x2: index * 10 + 5,
            y2: 5,
            stroke: "#1f2937",
            stroke_width: 2,
          }],
        },
      })),
    })),
  };
}

describe("parseTeacherSketchDeck", () => {
  it("accepts three-step legacy guides and eight-step guides", () => {
    expect(parseTeacherSketchDeck(serverDeckWithSteps(3))?.slides[0]?.steps).toHaveLength(3);
    expect(parseTeacherSketchDeck(serverDeckWithSteps(8))?.slides[0]?.steps).toHaveLength(8);
  });

  it("rejects drawing guides with fewer than three or more than eight steps", () => {
    expect(parseTeacherSketchDeck(serverDeckWithSteps(2))).toBeNull();
    expect(parseTeacherSketchDeck(serverDeckWithSteps(9))).toBeNull();
  });
});

describe("TeacherDeckPresentation", () => {
  it("shows the default draft status", () => {
    render(<TeacherDeckPresentation deck={deckWithDrawing()} onClose={() => undefined} />);
    expect(screen.getByText("Bản nháp")).toBeTruthy();
    expect(screen.getByText("Bản nháp · cần giáo viên rà soát trước khi sử dụng")).toBeTruthy();
  });

  it("shows an approved status without the review note", () => {
    render(<TeacherDeckPresentation deck={deckWithDrawing()} onClose={() => undefined} status={{ label: "Đã duyệt" }} />);
    expect(screen.getAllByText("Đã duyệt")).toHaveLength(2);
    expect(screen.queryByText(/cần giáo viên rà soát trước khi sử dụng/)).toBeNull();
  });

  it("shows and navigates the drawing steps", () => {
    const deck = parseTeacherSketchDeck(serverDeckWithSteps(8));
    expect(deck).not.toBeNull();
    if (!deck) throw new Error("The eight-step server deck should parse");

    render(<TeacherDeckPresentation deck={deck} onClose={() => undefined} />);

    for (let step = 1; step <= 8; step += 1) {
      const stepButton = screen.getByRole("button", { name: `Bước ${step}` });
      expect(stepButton.className).toContain("focus-visible:ring-2");
      fireEvent.click(stepButton);
      expect(stepButton.getAttribute("aria-current")).toBe("step");
      expect(screen.getByText(`Bước ${step} / 8`)).toBeTruthy();
      expect(screen.getByText(`Vẽ bước ${step}`)).toBeTruthy();
    }

  });

  it("composes prior solid strokes and highlights the current step accessibly", () => {
    render(<TeacherDeckPresentation deck={deckWithDrawing()} onClose={() => undefined} />);

    const image = screen.getByRole("img", { name: "Minh họa nét vẽ cho Draw a cat, bước 1 trên 4" });
    expect(image.querySelectorAll("line")).toHaveLength(1);
    expect(image.querySelector("line")?.getAttribute("stroke")).toBe("#2563eb");

    fireEvent.click(screen.getByRole("button", { name: "Bước 2" }));
    const lines = [...screen.getByRole("img").querySelectorAll("line")];
    expect(lines).toHaveLength(2);
    expect(lines.map((line) => line.getAttribute("stroke"))).toEqual(["#1f2937", "#2563eb"]);
  });

  it("asks the teacher to check AI draft drawings", () => {
    render(<TeacherDeckPresentation deck={deckWithDrawing("ai_draft")} onClose={() => undefined} />);

    expect(screen.getByText("Bản vẽ AI còn là bản nháp; giáo viên cần kiểm tra.")).toBeTruthy();
  });

  it("hides the generic placement and shows a specific placement", () => {
    const deck = parseTeacherSketchDeck(serverDeckWithSteps(4, false, (index) => (
      index === 0 ? "trên trang vẽ" : "trên dòng kẻ"
    )));
    if (!deck) throw new Error("The drawing guide should parse");

    render(<TeacherDeckPresentation deck={deck} onClose={() => undefined} />);

    expect(screen.queryByText("trên trang vẽ")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Bước 2" }));
    expect(screen.getByText("trên dòng kẻ")).toBeTruthy();
  });

  it("labels the step advance and the next-slide action", () => {
    const deck = parseTeacherSketchDeck(serverDeckWithSteps(3, true));
    if (!deck) throw new Error("The two-slide drawing guide should parse");

    render(<TeacherDeckPresentation deck={deck} onClose={() => undefined} />);

    fireEvent.click(screen.getByRole("button", { name: "Bước tiếp theo" }));
    expect(screen.getByText("Bước 2 / 3")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Bước 3" }));

    fireEvent.click(screen.getByRole("button", { name: "Slide tiếp theo" }));
    expect(screen.getByText("Slide 2 / 2")).toBeTruthy();
  });

  it("labels the final guide action as a restart and keeps its existing behavior", () => {
    const deck = parseTeacherSketchDeck(serverDeckWithSteps(3));
    if (!deck) throw new Error("The drawing guide should parse");

    render(<TeacherDeckPresentation deck={deck} onClose={() => undefined} />);

    fireEvent.click(screen.getByRole("button", { name: "Bước 3" }));
    fireEvent.click(screen.getByRole("button", { name: "Bắt đầu lại" }));

    expect(screen.getByText("Slide 1 / 1")).toBeTruthy();
    expect(screen.getByText("Bước 1 / 3")).toBeTruthy();
  });


});

describe("TeacherDeckPresentation drawing layout", () => {
  afterEach(cleanup);

  it("puts the step text beside the drawing without the missing-drawing note", () => {
    render(<TeacherDeckPresentation deck={deckWithDrawing()} onClose={() => undefined} />);
    const text = screen.getByTestId("deck-step-text");
    const drawing = screen.getByRole("img");
    expect(text.contains(drawing)).toBe(false);
    expect(drawing.closest(".teacher-deck-guide")?.contains(text)).toBe(true);
    expect(drawing.closest("section")?.className).toContain("teacher-deck-drawing-slide");
    expect(screen.queryByText(/chưa có hình vẽ mẫu/)).toBeNull();
  });

  it("says that there is no sample drawing only when the guide has none", () => {
    const deck = parseTeacherSketchDeck(serverDeckWithSteps(4));
    if (!deck) throw new Error("The drawing guide should parse");
    render(<TeacherDeckPresentation deck={deck} onClose={() => undefined} />);
    expect(screen.getByText("Bài này chưa có hình vẽ mẫu. Giáo viên hướng dẫn trẻ theo từng bước bằng lời.")).toBeTruthy();
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.queryByText(/dữ liệu hợp lệ/)).toBeNull();
  });
});

describe("TeacherDeckPresentation drawing source note", () => {
  afterEach(cleanup);

  it.each(["catalog", "recipe"] as const)("marks a %s picture as a reference sample", (source) => {
    render(<TeacherDeckPresentation deck={deckWithDrawing(source)} onClose={() => undefined} />);
    expect(screen.getByText("Hình mẫu tham khảo, không theo đúng từng bước hướng dẫn.")).toBeTruthy();
    expect(screen.queryByText(/Bản vẽ AI/)).toBeNull();
  });

  it("keeps the AI draft warning for an AI picture", () => {
    render(<TeacherDeckPresentation deck={deckWithDrawing("ai_draft")} onClose={() => undefined} />);
    expect(screen.getByText(/Bản vẽ AI còn là bản nháp/)).toBeTruthy();
    expect(screen.queryByText(/Hình mẫu tham khảo/)).toBeNull();
  });
});

describe("TeacherDeckPresentation recipe captions", () => {
  afterEach(cleanup);

  function captionedDeck(): TeacherSketchDeck {
    const deck = deckWithDrawing("recipe");
    const [slide, ...rest] = deck.slides;
    const steps = slide.steps.map((step, index) => ({
      ...step,
      drawing: step.drawing && { ...step.drawing, ...(index === 0 ? { caption: "Vẽ đầu mèo tròn." } : {}) },
    }));
    return { ...deck, slides: [{ ...slide, steps }, ...rest] };
  }

  it("shows the recipe words under the picture, and none on a step without new strokes", () => {
    render(<TeacherDeckPresentation deck={captionedDeck()} onClose={() => undefined} />);
    expect(screen.getByTestId("drawing-caption").textContent).toBe("Vẽ đầu mèo tròn.");
    expect(screen.getByText("Hình mẫu tham khảo, vẽ theo lời dưới hình.")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Bước tiếp theo" }));

    expect(screen.queryByTestId("drawing-caption")).toBeNull();
    expect(screen.getByText("Hình mẫu tham khảo, vẽ theo lời dưới hình.")).toBeTruthy();
  });

  it("keeps an older stored recipe deck with its previous note", () => {
    render(<TeacherDeckPresentation deck={deckWithDrawing("recipe")} onClose={() => undefined} />);
    expect(screen.queryByTestId("drawing-caption")).toBeNull();
    expect(screen.getByText("Hình mẫu tham khảo, không theo đúng từng bước hướng dẫn.")).toBeTruthy();
  });
});


it("renders the presentation outside the shell and retains keyboard controls", () => {
  const deck = parseTeacherSketchDeck(serverDeckWithSteps(4, true))!;
  const shell = document.createElement("div");
  document.body.appendChild(shell);
  let closed = false;
  const view = render(<TeacherDeckPresentation deck={deck} onClose={() => { closed = true; }} />, { container: shell });
  const dialog = screen.getByRole("dialog");
  expect(dialog.parentElement).toBe(document.body);
  expect(shell.contains(dialog)).toBe(false);
  fireEvent.keyDown(window, { key: "ArrowRight" });
  expect(screen.getByRole("region", { name: "Slide 2: Opening" })).toBeTruthy();
  fireEvent.keyDown(window, { key: "Escape" });
  expect(closed).toBe(true);
  view.unmount();
  shell.remove();
});

describe("TeacherDeckPresentation long text and empty activity parts", () => {
  function deckWithSlide(slide: Record<string, unknown>): TeacherSketchDeck {
    const server = serverDeckWithSteps(4);
    const base = { activity_ref: null, bullets: [], steps: [], goal: [], materials: [], preparation: [], instructions: [], safety_notes: [] };
    const parsed = parseTeacherSketchDeck({ ...server, slides: [...server.slides, { ...base, slide_index: 2, ...slide }] });
    if (!parsed) throw new Error("The deck should parse");
    return parsed;
  }

  it("shows every long knowledge note in a body that starts at the top and scrolls", () => {
    const notes = Array.from({ length: 14 }, (_, index) => `Ghi chú kiến thức dài số ${index + 1}: tổ là nơi chim đẻ trứng và nuôi con, trẻ quan sát rồi kể lại.`);
    render(<TeacherDeckPresentation deck={deckWithSlide({ kind: "subject_exploration", title: "Kiến thức", bullets: notes })} onClose={() => {}} />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    const body = screen.getByTestId("deck-slide-body");
    for (const note of notes) expect(body.textContent).toContain(note);
    expect(body.className).toContain("overflow-y-auto");
    expect(body.className).not.toContain("overflow-hidden");
    expect(body.getAttribute("tabindex")).toBe("0");
    const inner = body.firstElementChild as HTMLElement;
    // min-h-full keeps short text centred and lets long text grow from the top instead of being cut at both ends.
    expect(inner.className).toContain("min-h-full");
    expect(inner.className.split(" ")).not.toContain("h-full");
  });

  it("lets a long opening slide scroll too", () => {
    const bullets = Array.from({ length: 12 }, (_, index) => `Mục tiêu dài số ${index + 1}`);
    render(<TeacherDeckPresentation deck={deckWithSlide({ kind: "orientation", title: "Mở đầu", bullets })} onClose={() => {}} />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    const body = screen.getByTestId("deck-slide-body");
    expect(body.className).toContain("overflow-y-auto");
    expect((body.firstElementChild as HTMLElement).className).toContain("min-h-full");
  });

  it("hides materials and preparation when the activity has none, with no filler text", () => {
    render(<TeacherDeckPresentation deck={deckWithSlide({ kind: "approved_activity", title: "Làm tổ", activity_ref: "activity-1", goal: ["Tự làm một chiếc tổ"], instructions: ["Xếp rơm thành vòng tròn"] })} onClose={() => {}} />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.getByText("Tự làm một chiếc tổ")).toBeTruthy();
    expect(screen.getByText("Xếp rơm thành vòng tròn")).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Vật liệu" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Chuẩn bị" })).toBeNull();
    expect(screen.queryByText("Theo phần chuẩn bị trong giáo án.")).toBeNull();
    expect(screen.queryByText("Giáo viên chuẩn bị trước hoạt động.")).toBeNull();
  });

  it("still shows materials and preparation that the lesson gives", () => {
    render(<TeacherDeckPresentation deck={deckWithSlide({ kind: "approved_activity", title: "Làm tổ", activity_ref: "activity-1", goal: ["Tự làm một chiếc tổ"], materials: ["Rơm khô"], preparation: ["Bày khay vật liệu"], instructions: ["Xếp rơm thành vòng tròn"] })} onClose={() => {}} />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.getByRole("heading", { name: "Vật liệu" })).toBeTruthy();
    expect(screen.getByText("Rơm khô")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Chuẩn bị" })).toBeTruthy();
    expect(screen.getByText("Bày khay vật liệu")).toBeTruthy();
  });
});

describe("TeacherDeckPresentation lesson picture", () => {
  // Slide 1 is the drawing guide, slide 2 the opening slide "Opening".
  const deck = () => parseTeacherSketchDeck(serverDeckWithSteps(4, true))!;
  const openOpening = () => fireEvent.keyDown(window, { key: "ArrowRight" });

  it("shows the lesson picture on the opening slide, fitted inside it, with Vietnamese alt text", () => {
    render(<TeacherDeckPresentation deck={deck()} picture={{ status: "ready", url: "blob:lesson-picture" }} onClose={() => {}} />);
    expect(screen.queryByTestId("deck-lesson-picture")).toBeNull();
    openOpening();
    const image = screen.getByRole("img", { name: "Tranh minh họa của giáo án: Opening" }) as HTMLImageElement;
    expect(image.getAttribute("src")).toBe("blob:lesson-picture");
    expect(image.className).toContain("object-contain");
    expect(image.className).toContain("max-w-full");
    expect(image.className).toMatch(/max-h-\[/);
    expect(screen.getByTestId("deck-slide-body").contains(image)).toBe(true);
  });

  it("says that the picture is loading and shows no image yet", () => {
    render(<TeacherDeckPresentation deck={deck()} picture={{ status: "loading" }} onClose={() => {}} />);
    openOpening();
    expect(screen.getByText("Đang tải tranh minh họa…")).toBeTruthy();
    expect(screen.queryByRole("img", { name: /Tranh minh họa/ })).toBeNull();
  });

  it("hides a picture that the browser cannot draw", () => {
    render(<TeacherDeckPresentation deck={deck()} picture={{ status: "ready", url: "blob:broken" }} onClose={() => {}} />);
    openOpening();
    fireEvent.error(screen.getByRole("img", { name: /Tranh minh họa/ }));
    expect(screen.queryByRole("img", { name: /Tranh minh họa/ })).toBeNull();
    expect(screen.queryByTestId("deck-lesson-picture")).toBeNull();
  });

  it("keeps the opening slide layout unchanged when the lesson has no picture", () => {
    const withoutProp = render(<TeacherDeckPresentation deck={deck()} onClose={() => {}} />);
    openOpening();
    const plain = screen.getByTestId("deck-slide-body").innerHTML;
    expect(screen.queryByTestId("deck-lesson-picture")).toBeNull();
    withoutProp.unmount();
    render(<TeacherDeckPresentation deck={deck()} picture={null} onClose={() => {}} />);
    openOpening();
    expect(screen.getByTestId("deck-slide-body").innerHTML).toBe(plain);
    expect((screen.getByTestId("deck-slide-body").firstElementChild as HTMLElement).className).toBe("flex min-h-full items-center");
  });
});

describe("TeacherDeckPresentation activity label, filler text and scroll position", () => {
  function deckWithSlides(slides: Array<Record<string, unknown>>): TeacherSketchDeck {
    const server = serverDeckWithSteps(4);
    const base = { activity_ref: null, bullets: [], steps: [], goal: [], materials: [], preparation: [], instructions: [], safety_notes: [] };
    const parsed = parseTeacherSketchDeck({ ...server, slides: [...server.slides, ...slides.map((slide, index) => ({ ...base, slide_index: index + 2, ...slide }))] });
    if (!parsed) throw new Error("The deck should parse");
    return parsed;
  }
  const activity = { kind: "approved_activity", title: "Làm tổ", activity_ref: "activity-1", goal: ["Tự làm một chiếc tổ"], instructions: ["Xếp rơm thành vòng tròn"] };

  it("calls the activity slide approved only when the lesson is approved", () => {
    const approved = render(<TeacherDeckPresentation deck={deckWithSlides([activity])} onClose={() => {}} />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.getByText("Hoạt động đã duyệt")).toBeTruthy();
    approved.unmount();
    render(<TeacherDeckPresentation deck={deckWithSlides([activity])} activitiesApproved={false} onClose={() => {}} />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.getByText("Hoạt động")).toBeTruthy();
    expect(screen.queryByText("Hoạt động đã duyệt")).toBeNull();
  });

  it("shows no filler text for an empty goal, empty instructions or an empty list", () => {
    render(<TeacherDeckPresentation deck={deckWithSlides([{ kind: "approved_activity", title: "Làm tổ", activity_ref: "activity-1" }, { kind: "orientation", title: "Mở đầu" }, { kind: "subject_exploration", title: "Kiến thức" }])} onClose={() => {}} />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.queryByRole("heading", { name: "Mục tiêu" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Cách thực hiện" })).toBeNull();
    expect(screen.queryByText("Quan sát và khám phá chủ đề.")).toBeNull();
    expect(screen.queryByText("Thực hiện theo kế hoạch đã duyệt.")).toBeNull();
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.queryByText("Cùng quan sát chủ đề và chia sẻ điều con nhận ra.")).toBeNull();
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.queryByText("Cùng quan sát và nói về những gì mình nhìn thấy.")).toBeNull();
  });

  it("starts each slide body afresh, so a scrolled slide does not leave the next one scrolled", () => {
    const notes = (label: string) => Array.from({ length: 12 }, (_, index) => `${label} ${index + 1}`);
    render(<TeacherDeckPresentation deck={deckWithSlides([{ kind: "subject_exploration", title: "Kiến thức 1", bullets: notes("Ghi chú A") }, { kind: "subject_exploration", title: "Kiến thức 2", bullets: notes("Ghi chú B") }])} onClose={() => {}} />);
    fireEvent.keyDown(window, { key: "ArrowRight" });
    const first = screen.getByTestId("deck-slide-body");
    fireEvent.keyDown(window, { key: "ArrowRight" });
    const second = screen.getByTestId("deck-slide-body");
    expect(second).not.toBe(first);
    expect(second.textContent).toContain("Ghi chú B 12");
  });
});
