import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { TeacherProjectionPage } from "../TeacherProjectionPage";
import { teacherOccurrenceApi } from "../../../../shared/api/teacherOccurrenceApi";
import { teacherRunApi } from "../../../../shared/api/teacherRunApi";
import { projectionCopy as text } from "../../services/teacherRunCopy";
import { BackendApiError } from "../../../../shared/api/backendApi";
import { NOT_FOUND_OR_NO_ACCESS } from "../../../../shared/api/teacherHttp";

const id = "12345678-1234-1234-1234-123456789abc";
const runId = "12345678-1234-1234-1234-123456789abd";
const generation = "12345678-1234-1234-1234-123456789abe";
const occurrence = { occurrence_id: id, title: "Buổi học", revision: 1, state: "APPROVED", sample_video: { slot_state: "AVAILABLE", run_ref: null, claimed_at: null } };
const run = { run_id: runId, occurrence_id: id, run_state: "VIDEO_READY", video: { current_generation_id: generation, playback: { state: "AVAILABLE" } } };
function setup(o: unknown = occurrence, r: unknown = run, byId: unknown = run) {
  const get = vi.spyOn(teacherOccurrenceApi, "get").mockResolvedValue({ data: o, etag: '"1"', notModified: false } as never);
  vi.spyOn(teacherRunApi, "active").mockResolvedValue({ request_id: "r", story_run: r } as never);
  const getRun = vi.spyOn(teacherRunApi, "get").mockResolvedValue({ data: { request_id: "r", story_run: byId }, etag: '"1"', notModified: false } as never);
  const confirm = vi.spyOn(teacherRunApi, "projectionConfirm").mockResolvedValue({ run_id: runId, generation_id: generation, confirmed_at: "2026-01-01T00:00:00Z", plan: { is_current: false } } as never);
  const view = render(<MemoryRouter initialEntries={[`/?occurrence=${id}`]}><TeacherProjectionPage /></MemoryRouter>);
  return { get, getRun, confirm, view };
}
// By default the server holds no confirmation; a test that needs one overrides this.
beforeEach(() => { vi.spyOn(teacherRunApi, "projectionToken").mockRejectedValue(new BackendApiError("raw", "INVALID_STATE_TRANSITION", 409)); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); window.sketch2lifeAuth = undefined; });
describe("class projection", () => {
  it("shows an empty state with a session picker for a missing occurrence", () => { render(<MemoryRouter><TeacherProjectionPage /></MemoryRouter>); expect(screen.getByRole("region", { name: "Chọn buổi dạy" })).toBeTruthy(); expect(screen.getByRole("button", { name: "Tiếp tục" })).toBeTruthy(); expect(screen.getByRole("link", { name: /Buổi dạy/ }).getAttribute("href")).toBe("/teacher/t04-session-sketch-deck"); });
  it.each([null, { ...run, occurrence_id: "another" }, { ...run, run_state: "DRAFT" }, { ...run, video: { ...run.video, playback: { state: "PENDING" } } }])("does not offer confirmation for an ineligible run %#", async value => { setup(occurrence, value); await screen.findByText(text.unavailable); expect(screen.queryByRole("button", { name: text.confirm })).toBeNull(); });
  it.each(["DRAFT", "ARCHIVED"])("does not offer confirmation for occurrence %s", async state => { setup({ ...occurrence, state }); await screen.findByText(text.unavailable); expect(screen.queryByRole("button", { name: text.confirm })).toBeNull(); });
  it("requires acknowledgement and re-reads the claim after confirmation", async () => { const { get, confirm } = setup(); const button = await screen.findByRole("button", { name: text.confirm }) as HTMLButtonElement; expect(button.disabled).toBe(true); fireEvent.click(screen.getByRole("checkbox")); fireEvent.click(button); await screen.findByText(text.planNote); expect(confirm).toHaveBeenCalledWith(id, 1, runId, generation, expect.any(String)); await waitFor(() => expect(get).toHaveBeenCalledTimes(2)); expect(screen.queryByText(runId)).toBeNull(); });
  it("shows the dead end for a projection claimed before Complete", async () => { const completed = { ...run, run_state: "COMPLETED", timeline: [{ event: "RUN_COMPLETED", at: "2026-01-01T00:00:10Z" }] }; setup({ ...occurrence, state: "SAMPLE_USED", sample_video: { slot_state: "CLAIMED", run_ref: runId, claimed_at: "2026-01-01T00:00:05Z" } }, null, completed); expect(await screen.findByText(text.deadEnd)).toBeTruthy(); expect(screen.queryByRole("button", { name: text.play })).toBeNull(); });
  it("confirms a completed run while its sample slot is still available", async () => { const completed = { ...run, run_state: "COMPLETED", timeline: [{ event: "RUN_COMPLETED", at: "2026-01-01T00:00:10Z" }] }; const { confirm } = setup({ ...occurrence, sample_video: { slot_state: "AVAILABLE", run_ref: runId, claimed_at: null } }, null, completed); await acknowledge(); await waitFor(() => expect(confirm).toHaveBeenCalledWith(id, 1, runId, generation, expect.any(String))); await screen.findByRole("button", { name: text.play }); });
  it("requires repeat confirmation before playback for a completed run claimed after Complete", async () => { const completed = { ...run, run_state: "COMPLETED", timeline: [{ event: "RUN_COMPLETED", at: "2026-01-01T00:00:10Z" }] }; const { confirm } = setup({ ...occurrence, state: "SAMPLE_USED", sample_video: { slot_state: "CLAIMED", run_ref: runId, claimed_at: "2026-01-01T00:00:11Z" } }, null, completed); expect(screen.queryByRole("button", { name: text.play })).toBeNull(); await acknowledge(); await waitFor(() => expect(confirm).toHaveBeenCalledWith(id, 1, runId, generation, expect.any(String))); expect(await screen.findByRole("button", { name: text.play })).toBeTruthy(); });
  it("requires confirmation for the current generation when this run already claimed the sample slot", async () => { const currentGeneration = "12345678-1234-1234-1234-123456789abf"; const currentRun = { ...run, video: { ...run.video, current_generation_id: currentGeneration } }; const claimed = { ...occurrence, state: "SAMPLE_USED", sample_video: { slot_state: "CLAIMED", run_ref: runId, claimed_at: "2026-01-01T00:00:00Z" } }; const { confirm } = setup(claimed, currentRun, currentRun); confirm.mockResolvedValue({ run_id: runId, generation_id: currentGeneration, confirmed_at: "2026-01-01T00:00:00Z", plan: { is_current: true } } as never); expect(await screen.findByText(text.confirmationRequired)).toBeTruthy(); expect(screen.queryByRole("button", { name: text.play })).toBeNull(); await acknowledge(); expect(confirm).toHaveBeenCalledWith(id, 1, runId, currentGeneration, expect.any(String)); expect(await screen.findByRole("button", { name: text.play })).toBeTruthy(); });
  it.each(["VIDEO_QUEUED", "VIDEO_GENERATING"])("offers refresh while the video is %s", async runState => { const pending = { ...run, run_state: runState, video: { ...run.video, current_generation_id: null, playback: { state: "UNAVAILABLE" } } }; const { get } = setup(occurrence, pending); expect(await screen.findByText(text.waiting)).toBeTruthy(); fireEvent.click(screen.getByRole("button", { name: text.refresh })); await waitFor(() => expect(get).toHaveBeenCalledTimes(2)); });
});
async function acknowledge() { const button = await screen.findByRole("button", { name: text.confirm }); fireEvent.click(screen.getByRole("checkbox")); fireEvent.click(button); }
it("C20 confirmation retries reuse a key and a 4xx drops it", async () => { const {confirm} = setup(); confirm.mockRejectedValueOnce(new BackendApiError("raw", "NETWORK_ERROR", 0)).mockRejectedValueOnce(new BackendApiError("raw", "INVALID_STATE_TRANSITION", 409)); await acknowledge(); await screen.findByRole("alert"); fireEvent.click(screen.getByRole("button",{name:text.confirm})); await waitFor(()=>expect(confirm).toHaveBeenCalledTimes(2)); await waitFor(()=>expect((screen.getByRole("button",{name:text.confirm}) as HTMLButtonElement).disabled).toBe(false)); fireEvent.click(screen.getByRole("button",{name:text.confirm})); await waitFor(()=>expect(confirm).toHaveBeenCalledTimes(3)); expect(confirm.mock.calls[1][4]).toBe(confirm.mock.calls[0][4]); expect(confirm.mock.calls[2][4]).not.toBe(confirm.mock.calls[1][4]); });
it("C20 stale revision reloads and uses a new confirmation key", async () => { const {get,confirm} = setup(); get.mockResolvedValue({data:{...occurrence,revision:2},etag:'"2"',notModified:false} as never); confirm.mockRejectedValueOnce(new BackendApiError("raw","STALE_REVISION",409)); await acknowledge(); await waitFor(()=>expect(get).toHaveBeenCalledTimes(2)); expect(confirm).toHaveBeenCalledTimes(1); await waitFor(()=>expect((screen.getByRole("checkbox") as HTMLInputElement).checked).toBe(false)); fireEvent.click(screen.getByRole("checkbox")); fireEvent.click(screen.getByRole("button",{name:text.confirm})); await waitFor(()=>expect(confirm).toHaveBeenCalledTimes(2)); expect(confirm.mock.calls[1][1]).toBe(2); expect(confirm.mock.calls[1][4]).not.toBe(confirm.mock.calls[0][4]); });
it.each([[403,"ACTION_NOT_ALLOWED","giáo viên phụ trách"],[409,"INVALID_STATE_TRANSITION","trạng thái có thể xác nhận lại"],[409,"SAMPLE_VIDEO_ALREADY_EXISTS","đã có video mẫu"],[503,"PROVIDER_UNAVAILABLE","tạm thời chưa sẵn sàng"]] as const)("C22 maps projection error %s %s without exposing the raw message", async (status,code,expected) => { const {confirm}=setup(); confirm.mockRejectedValue(new BackendApiError("secret raw",code,status)); await acknowledge(); expect((await screen.findByRole("alert")).textContent).toContain(expected); expect(document.body.textContent).not.toContain("secret raw"); });
it("C26 confirmation 404 clears the occurrence and stops", async () => { const {confirm}=setup(); confirm.mockRejectedValue(new BackendApiError("secret raw","RESOURCE_NOT_FOUND",404)); await acknowledge(); expect((await screen.findByRole("alert")).textContent).toBe(NOT_FOUND_OR_NO_ACCESS); expect(screen.queryByText("Buổi học")).toBeNull(); expect(confirm).toHaveBeenCalledTimes(1); });
it("C25 regenerated video after the confirmation reread requires another confirmation", async () => { setup(); vi.mocked(teacherRunApi.active).mockResolvedValue({request_id:"r",story_run:{...run,video:{...run.video,current_generation_id:"12345678-1234-1234-1234-123456789abf"}}} as never); const token=vi.spyOn(teacherRunApi,"projectionToken"); await acknowledge(); await waitFor(()=>expect(teacherRunApi.active).toHaveBeenCalledTimes(2)); expect(screen.queryByRole("button",{name:text.play})).toBeNull(); expect(screen.getByRole("button",{name:text.confirm})).toBeTruthy(); expect(token).not.toHaveBeenCalled(); });
it("C23 projection playback requests a token without key or body and uses it for the stream",async()=>{window.sketch2lifeAuth={getIdToken:async()=>"bearer"};const create=vi.fn().mockReturnValue("blob:projection");const revoke=vi.fn();class StubURL extends URL{static createObjectURL=create;static revokeObjectURL=revoke;}vi.stubGlobal("URL",StubURL);const f=vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({token:"projection-secret",stream_path:`/v1/story-runs/${runId}/playback`}),{status:200})).mockResolvedValueOnce(new Response(new Uint8Array([1,2]),{status:200}));vi.stubGlobal("fetch",f);vi.mocked(teacherRunApi.projectionToken).mockRestore();const owner=vi.spyOn(teacherRunApi,"ownerToken");const child=vi.spyOn(teacherRunApi,"draw");setup();await acknowledge();fireEvent.click(await screen.findByRole("button",{name:text.play}));await waitFor(()=>expect(create).toHaveBeenCalledTimes(1));const [tokenUrl,tokenInit]=f.mock.calls[0] as [string,RequestInit];expect(tokenUrl.endsWith(`/v1/lesson-occurrences/${id}/projection-playback-token`)).toBe(true);expect(tokenInit.method).toBe("POST");expect(tokenInit.body).toBeUndefined();expect(new Headers(tokenInit.headers).get("Idempotency-Key")).toBeNull();const streamHeaders=new Headers(f.mock.calls[1][1].headers);expect(streamHeaders.get("Authorization")).toBe("Bearer bearer");expect(streamHeaders.get("X-Playback-Token")).toBe("projection-secret");expect(streamHeaders.get("Range")).toBe("bytes=0-4194303");expect(document.body.textContent).not.toContain("projection-secret");expect(owner).not.toHaveBeenCalled();expect(child).not.toHaveBeenCalled();});
it.each(["token","stream"])("C26 projection %s 404 clears state with uniform copy",async failure=>{window.sketch2lifeAuth={getIdToken:async()=>"bearer"};setup();vi.spyOn(teacherRunApi,"projectionToken").mockImplementation(async()=>{if(failure==="token")throw new BackendApiError("secret","RESOURCE_NOT_FOUND",404);return {contract:"ProjectionPlaybackTokenV1",token:"secret",stream_path:`/v1/story-runs/${runId}/playback`,expires_at:"later",media_type:"video/mp4"};});vi.stubGlobal("fetch",vi.fn().mockResolvedValue(new Response(null,{status:404})));await acknowledge();fireEvent.click(await screen.findByRole("button",{name:text.play}));expect((await screen.findByRole("alert")).textContent).toBe(NOT_FOUND_OR_NO_ACCESS);expect(screen.queryByText("Buổi học")).toBeNull();expect(screen.queryByRole("button",{name:text.play})).toBeNull();});
it("C21 page sends the exact canonical projection confirmation request",async()=>{window.sketch2lifeAuth={getIdToken:async()=>"bearer"};const {confirm}=setup();confirm.mockRestore();const fetcher=vi.fn().mockResolvedValue(new Response(JSON.stringify({run_id:runId,generation_id:generation,confirmed_at:"2026-01-01T00:00:00Z",plan:{is_current:true}}),{status:200}));vi.stubGlobal("fetch",fetcher);await acknowledge();await screen.findByRole("button",{name:text.play});const [url,init]=fetcher.mock.calls[0] as [string,RequestInit];expect(url.endsWith(`/v1/lesson-occurrences/${id}/projection-confirmation`)).toBe(true);expect(init.method).toBe("POST");const headers=new Headers(init.headers);expect(headers.get("If-Match")).toBe('"1"');expect(headers.get("Idempotency-Key")).toMatch(/^[\x21-\x7e]{1,128}$/);expect(JSON.parse(String(init.body))).toEqual({run_id:runId,generation_id:generation,audience:"CLASS",use:"CLASS_PROJECTION"});});
it("C24 class view omits private run details from visible and persistent surfaces",async()=>{const log=vi.spyOn(console,"log");const warn=vi.spyOn(console,"warn");const error=vi.spyOn(console,"error");setup(occurrence,{...run,context_snapshot:{age_months:48,child_name:"Bé Hoa"},story:{title:"private-story"},asset_ref:"upl_secret"});await acknowledge();await screen.findByRole("button",{name:text.play});for(const surface of [document.body.textContent ?? "",location.href,JSON.stringify(localStorage),JSON.stringify(sessionStorage),JSON.stringify(log.mock.calls),JSON.stringify(warn.mock.calls),JSON.stringify(error.mock.calls)]) for(const secret of [runId,"Bé Hoa","48","private-story","upl_secret"]) expect(surface).not.toContain(secret);});
it("C26 unmount aborts an in-flight projection stream",async()=>{window.sketch2lifeAuth={getIdToken:async()=>"bearer"};let signal:AbortSignal|undefined;vi.stubGlobal("fetch",vi.fn((_url,init:RequestInit)=>{signal=init.signal as AbortSignal;return new Promise(()=>{});}));vi.spyOn(teacherRunApi,"projectionToken").mockResolvedValue({contract:"ProjectionPlaybackTokenV1",token:"secret",stream_path:`/v1/story-runs/${runId}/playback`,expires_at:"later",media_type:"video/mp4"});const view=setup();void view;await acknowledge();fireEvent.click(await screen.findByRole("button",{name:text.play}));await waitFor(()=>expect(signal).toBeDefined());cleanup();expect(signal?.aborted).toBe(true);});
it("D6 projection revokes object URLs on replacement and unmount",async()=>{window.sketch2lifeAuth={getIdToken:async()=>"bearer"};const create=vi.fn().mockReturnValueOnce("blob:first").mockReturnValueOnce("blob:second");const revoke=vi.fn();class StubURL extends URL {static createObjectURL=create;static revokeObjectURL=revoke;}vi.stubGlobal("URL",StubURL);vi.stubGlobal("fetch",vi.fn().mockImplementation(async()=>new Response(new Uint8Array([1]),{status:200})));vi.spyOn(teacherRunApi,"projectionToken").mockResolvedValue({contract:"ProjectionPlaybackTokenV1",token:"secret",stream_path:`/v1/story-runs/${runId}/playback`,expires_at:"later",media_type:"video/mp4"});const {view}=setup();await acknowledge();fireEvent.click(await screen.findByRole("button",{name:text.play}));await waitFor(()=>expect(create).toHaveBeenCalledTimes(1));fireEvent.click(screen.getByRole("button",{name:text.play}));await waitFor(()=>expect(create).toHaveBeenCalledTimes(2));expect(revoke).toHaveBeenCalledWith("blob:first");view.unmount();expect(revoke).toHaveBeenCalledWith("blob:second");});
it("D6 second projection stream 401 shows the calm message and stops",async()=>{window.sketch2lifeAuth={getIdToken:async()=>"bearer"};const grant=vi.spyOn(teacherRunApi,"projectionToken").mockResolvedValue({contract:"ProjectionPlaybackTokenV1",token:"secret",stream_path:`/v1/story-runs/${runId}/playback`,expires_at:"later",media_type:"video/mp4"});const f=vi.fn().mockImplementation(async()=>new Response(null,{status:401}));vi.stubGlobal("fetch",f);setup();await acknowledge();fireEvent.click(await screen.findByRole("button",{name:text.play}));expect((await screen.findByRole("alert")).textContent).toBe(text.playbackError);expect(grant).toHaveBeenCalledTimes(2);expect(f).toHaveBeenCalledTimes(2);});

describe("TeacherProjectionPage after completion without a confirmation", () => {
  afterEach(() => window.localStorage.clear());
  const completed = { ...run, run_state: "COMPLETED" };

  it("finds the completed run this browser remembers and confirms it", async () => {
    window.localStorage.setItem(`s2l.teacher.sample-run.${id}`, runId);
    const { getRun, confirm } = setup(occurrence, null, completed);
    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: text.confirm }));
    expect(getRun).toHaveBeenCalledWith(runId);
    await waitFor(() => expect(confirm).toHaveBeenCalledWith(id, 1, runId, generation, expect.any(String)));
    expect(await screen.findByRole("button", { name: text.play })).toBeTruthy();
  });

  it("keeps the page when the remembered run is not readable by this teacher", async () => {
    window.localStorage.setItem(`s2l.teacher.sample-run.${id}`, runId);
    const { getRun } = setup(occurrence, null);
    getRun.mockRejectedValue(new BackendApiError("", "RESOURCE_NOT_FOUND", 404));
    expect(await screen.findByText(text.unavailable)).toBeTruthy();
    expect(screen.getAllByText("Buổi học").length).toBeGreaterThan(0);
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

it("marks the confirmed projection panel, but not its confirmation step", async () => {
  setup(); await screen.findByText(text.confirmationRequired);
  expect(document.querySelector('[data-s2l-presenting="true"]')).toBeNull();
  await acknowledge(); await screen.findByRole("button", { name: text.play });
  expect(document.querySelector('[data-s2l-presenting="true"]')).toBeTruthy();
});

const claimedSlot = { ...occurrence, state: "SAMPLE_USED", sample_video: { slot_state: "CLAIMED", run_ref: runId, claimed_at: "2026-01-01T00:00:05Z" } };
const grant = { contract: "ProjectionPlaybackTokenV1", token: "secret", stream_path: `/v1/story-runs/${runId}/playback`, expires_at: "later", media_type: "video/mp4" } as const;

it("does not ask again for a video the server says is already confirmed", async () => {
  setup(claimedSlot); vi.mocked(teacherRunApi.projectionToken).mockResolvedValue(grant);
  expect(await screen.findByRole("button", { name: text.play })).toBeTruthy();
  expect(screen.getByText(text.alreadyConfirmed)).toBeTruthy();
  expect(screen.queryByRole("checkbox")).toBeNull();
});

it("asks for confirmation when the server does not grant playback", async () => {
  setup(claimedSlot);
  expect(await screen.findByRole("checkbox")).toBeTruthy();
  expect(screen.queryByRole("button", { name: text.play })).toBeNull();
});

it("asks again when a confirmed video is later refused at playback", async () => {
  setup(claimedSlot);
  vi.mocked(teacherRunApi.projectionToken).mockResolvedValueOnce(grant);
  fireEvent.click(await screen.findByRole("button", { name: text.play }));
  expect(await screen.findByRole("checkbox")).toBeTruthy();
});
