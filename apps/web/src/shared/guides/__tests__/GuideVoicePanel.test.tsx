import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GuideVoicePanel, audioLine } from "../GuideVoicePanel";
import { guideApi, type GuideDoc, type VoiceState } from "../guideApi";

const doc: GuideDoc = { schema_version: "sketch2life.guide-customization.v1", subject_id: "cat", status: "DRAFT", uploads: {}, steps: [] };
const voice: VoiceState = {
  voice_id: "vieneu-v3-turbo/hai-dang",
  voices: [{ voice_id: "vieneu-v3-turbo/hai-dang", label_vi: "Hải Đăng — nam" }, { voice_id: "vieneu-v3-turbo/ngoc-huyen", label_vi: "Ngọc Huyền — nữ" }],
  audio: { total: 10, ready: 7, failed: 0, pending: 3 },
};
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("says how far the voices are made, in plain words", () => {
  expect(audioLine({ total: 10, ready: 7, failed: 0, pending: 3 })).toBe("Đang tạo giọng: 7/10 câu đã xong");
  expect(audioLine({ total: 10, ready: 10, failed: 0, pending: 0 })).toBe("Đủ giọng đọc: 10/10 câu");
  expect(audioLine({ total: 10, ready: 8, failed: 2, pending: 0 })).toContain("2 câu chưa tạo được giọng");
});

it("lets the author pick a voice and keeps it in the guide", () => {
  const onChange = vi.fn();
  render(<GuideVoicePanel doc={doc} onChange={onChange} onError={() => undefined} voice={voice} busy={false} />);
  fireEvent.change(screen.getByLabelText("Giọng đọc của bài này"), { target: { value: "vieneu-v3-turbo/ngoc-huyen" } });
  expect(onChange).toHaveBeenCalledWith({ ...doc, voice_id: "vieneu-v3-turbo/ngoc-huyen" });
});

it("asks for the sample in the chosen voice and plays it when it is ready", async () => {
  const ask = vi.spyOn(guideApi, "previewVoice").mockResolvedValue({ clip_id: "c".repeat(64), state: "ready" });
  vi.spyOn(guideApi, "audioUrl").mockResolvedValue("blob:x");
  const play = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("Audio", class { play = play; });
  render(<GuideVoicePanel doc={{ ...doc, voice_id: "vieneu-v3-turbo/ngoc-huyen" }} onChange={() => undefined} onError={() => undefined} voice={voice} busy={false} />);
  fireEvent.click(screen.getByRole("button", { name: /Nghe thử bằng giọng Ngọc Huyền/ }));
  await waitFor(() => expect(play).toHaveBeenCalled());
  expect(ask).toHaveBeenCalledWith(expect.stringContaining("Xin chào"), "vieneu-v3-turbo/ngoc-huyen");
  vi.unstubAllGlobals();
});

it("shows the system voice choice to an admin only", () => {
  const { rerender } = render(<GuideVoicePanel doc={doc} onChange={() => undefined} onError={() => undefined} voice={voice} busy={false} />);
  expect(screen.queryByLabelText(/Giọng mặc định của hệ thống/)).toBeNull();
  rerender(<GuideVoicePanel doc={doc} onChange={() => undefined} onError={() => undefined} voice={voice} busy={false} isAdmin />);
  expect(screen.getByLabelText(/Giọng mặc định của hệ thống/)).toBeTruthy();
});
