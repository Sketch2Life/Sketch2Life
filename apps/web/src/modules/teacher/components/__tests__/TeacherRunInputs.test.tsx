import { afterEach, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { TeacherRunInputs } from "../TeacherRunInputs";
import { teacherRunApi, type TeacherRun } from "../../../../shared/api/teacherRunApi";
import * as uploads from "../../../../shared/api/teacherOccurrenceApi";
import { BackendApiError } from "../../../../shared/api/backendApi";
import { inputCopy as c } from "../../services/teacherRunCopy";
const run = (extra: Partial<TeacherRun> = {}) => ({run_id:"run",run_state:"INPUT_REVIEW",run_revision:4,context_revision:2,context_confirmed:false,context_snapshot_sha256:"abc",context_snapshot:{age_months:48,objectives:["Vẽ"],teacher_direction:"Quan sát",activity_title:"Vẽ cây"},candidate:null,understanding_revision:null,job_state:null,...extra} as TeacherRun);
function setup(value=run(), initialTranscript: unknown = undefined) {const fail=vi.fn();const refresh=vi.fn(async()=>{});const lifecycle=vi.fn();vi.spyOn(teacherRunApi,"transcript").mockResolvedValue((initialTranscript ?? {state:"NONE",text:null,transcript_revision:null,transcript_sha256:null}) as never);const view=render(<TeacherRunInputs run={value} refresh={refresh} fail={fail} lifecycle={lifecycle}/>);const update=(next:TeacherRun)=>view.rerender(<TeacherRunInputs run={next} refresh={refresh} fail={fail} lifecycle={lifecycle}/>);return {fail,refresh,lifecycle,update};}
afterEach(()=>{cleanup();vi.restoreAllMocks();});
it("counts idea and transcript edits up to 500 characters", async () => {
  setup(run(), { state: "NEEDS_CONFIRMATION", text: "old", transcript_revision: 7, transcript_sha256: "hash", origin: "ASR" });
  for (const [label, value] of [[c.idea, "abc"], [c.correction, "abcd"]]) {
    const field = await screen.findByLabelText(label);
    expect(field.getAttribute("maxlength")).toBe("500");
    fireEvent.change(field, { target: { value } });
    expect(field.nextElementSibling?.textContent).toBe(`${value.length}/500 ký tự`);
  }
});

it("counts the candidate subject up to 160 characters", () => {
  setup(run({ run_state: "SUBJECT_REVIEW", candidate: { candidate_subject: "tree", visible_features: [] }, understanding_revision: 3 }));
  expect(screen.getByLabelText(c.subject).getAttribute("maxlength")).toBe("160");
  expect(screen.getByText("4/160 ký tự")).toBeTruthy();
});

it("reports upload progress and retries a failed session with a fresh key",async()=>{
  setup();
  let rejectUpload!: (error: Error) => void;
  const upload=vi.spyOn(uploads,"uploadFileForPurpose").mockImplementationOnce(async(_file,_run,_purpose,_media,options)=>new Promise((_resolve,reject)=>{options?.onSession?.({upload_id:"failed",state:"OPEN"} as never);rejectUpload=reject;})).mockResolvedValueOnce("asset");
  vi.spyOn(uploads.teacherOccurrenceApi,"getUpload").mockResolvedValue({upload_id:"failed",state:"FAILED",error_code:"MALWARE_DETECTED"} as never);
  vi.spyOn(teacherRunApi,"attachArtwork").mockResolvedValue({} as never);
  fireEvent.change(screen.getByLabelText(c.drawing),{target:{files:[new File(["x"],"art.png")]}});
  fireEvent.click(screen.getByRole("button",{name:c.upload}));
  expect(screen.getByRole("status").textContent).toContain("Đang tải ảnh lên.");
  rejectUpload(new BackendApiError("rejected","MALWARE_DETECTED",422));
  expect((await screen.findByRole("alert")).textContent).toContain("tệp không qua được kiểm tra an toàn");
  await waitFor(()=>expect((screen.getByRole("button",{name:c.upload}) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button",{name:c.upload}));
  await waitFor(()=>expect(upload).toHaveBeenCalledTimes(2));
  expect(upload.mock.calls[0][4]?.keys?.create).not.toBe(upload.mock.calls[1][4]?.keys?.create);
  expect((await screen.findByRole("status")).textContent).toContain("Tải ảnh thành công.");
});
it("shows audio upload success",async()=>{
  setup();vi.spyOn(uploads,"uploadFileForPurpose").mockResolvedValue("asset");vi.spyOn(teacherRunApi,"idea").mockResolvedValue({} as never);
  fireEvent.change(screen.getByLabelText(c.audio),{target:{files:[new File(["x"],"sound.wav")]}});
  fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));
  expect((await screen.findByRole("status")).textContent).toContain("Tải tệp ghi âm thành công.");
});
it("sends a trimmed text idea with the current run revision",async()=>{setup();const send=vi.spyOn(teacherRunApi,"idea").mockResolvedValue({} as never);fireEvent.change(screen.getByLabelText(c.idea),{target:{value:"  hello  "}});fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));await waitFor(()=>expect(send).toHaveBeenCalledWith("run",{expected_run_revision:4,text:"hello"},expect.any(String)));});
it("refuses a whitespace only idea before a request",async()=>{setup();const send=vi.spyOn(teacherRunApi,"idea");fireEvent.change(screen.getByLabelText(c.idea),{target:{value:"   "}});fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));expect(screen.getByText(c.invalidIdea)).toBeTruthy();expect(send).not.toHaveBeenCalled();});
it("uploads artwork and posts the returned handle with its revision",async()=>{setup();const upload=vi.spyOn(uploads,"uploadFileForPurpose").mockResolvedValue("upl_secret");const attach=vi.spyOn(teacherRunApi,"attachArtwork").mockResolvedValue({} as never);fireEvent.change(screen.getByLabelText(c.drawing),{target:{files:[new File(["x"],"art.png")]}});fireEvent.click(screen.getByRole("button",{name:c.upload}));await waitFor(()=>expect(attach).toHaveBeenCalledWith("run","upl_secret",4,expect.any(String)));expect(upload).toHaveBeenCalledWith(expect.any(File),"run","RUN_ARTWORK","image/png",expect.any(Object));expect(document.body.textContent).not.toContain("upl_secret");});
it("refuses a bad image before any upload",async()=>{const {fail}=setup();const upload=vi.spyOn(uploads,"uploadFileForPurpose");fireEvent.change(screen.getByLabelText(c.drawing),{target:{files:[new File(["x"],"art.pdf")]}});fireEvent.click(screen.getByRole("button",{name:c.upload}));await waitFor(()=>expect(fail).toHaveBeenCalled());expect(upload).not.toHaveBeenCalled();});
it("sends the context revision and hash",async()=>{setup(run({run_state:"PREPARATION_REVIEW"}));const confirm=vi.spyOn(teacherRunApi,"confirmContext").mockResolvedValue({} as never);fireEvent.click(screen.getByRole("button",{name:c.confirmContext}));await waitFor(()=>expect(confirm).toHaveBeenCalledWith("run",2,"abc",expect.any(String)));});
it("confirms a candidate subject with its understanding revision and rereads the run",async()=>{const m=setup(run({run_state:"SUBJECT_REVIEW",candidate:{candidate_subject:"tree",visible_features:["green"]},understanding_revision:3}));const confirm=vi.spyOn(teacherRunApi,"confirmSubject").mockResolvedValue({decision:"CONFIRMED"} as never);fireEvent.click(screen.getByRole("button",{name:c.confirmSubject}));await waitFor(()=>expect(confirm).toHaveBeenCalledWith("run",3,"tree",expect.any(String)));expect(m.refresh).toHaveBeenCalledTimes(1);});
it("requires an entered subject for a null candidate",async()=>{setup(run({run_state:"SUBJECT_REVIEW",candidate:{candidate_subject:null,visible_features:["green"]},understanding_revision:3}));const confirm=vi.spyOn(teacherRunApi,"confirmSubject").mockResolvedValue({decision:"RERUN_REQUESTED"} as never);fireEvent.click(screen.getByRole("button",{name:c.confirmSubject}));expect(screen.getByText(c.invalidSubject)).toBeTruthy();fireEvent.change(screen.getByLabelText(c.subject),{target:{value:"tree"}});fireEvent.click(screen.getByRole("button",{name:c.confirmSubject}));await waitFor(()=>expect(confirm).toHaveBeenCalledWith("run",3,"tree",expect.any(String)));});
it("refreshes on stale revision without repeating the command",async()=>{const m=setup(run({run_state:"PREPARATION_REVIEW"}));const confirm=vi.spyOn(teacherRunApi,"confirmContext").mockRejectedValue(new BackendApiError("stale","STALE_REVISION",409));fireEvent.click(screen.getByRole("button",{name:c.confirmContext}));await waitFor(()=>expect(m.refresh).toHaveBeenCalledTimes(1));expect(confirm).toHaveBeenCalledTimes(1);});

it("sends correction with the transcript revision read from the server",async()=>{setup(run(),{state:"NEEDS_CONFIRMATION",text:"old",transcript_revision:7,transcript_sha256:"hash",origin:"ASR"});const send=vi.spyOn(teacherRunApi,"idea").mockResolvedValue({} as never);fireEvent.change(await screen.findByLabelText(c.correction),{target:{value:" corrected "}});fireEvent.click(screen.getByRole("button",{name:c.saveCorrection}));await waitFor(()=>expect(send).toHaveBeenCalledWith("run",{expected_run_revision:4,transcript_correction:{base_revision:7,text:"corrected"}},expect.any(String)));});
it("confirms the transcript revision and hash read from the server",async()=>{setup(run(),{state:"NEEDS_CONFIRMATION",text:"old",transcript_revision:7,transcript_sha256:"hash",origin:"ADULT_CORRECTION"});const confirm=vi.spyOn(teacherRunApi,"confirmTranscript").mockResolvedValue({} as never);fireEvent.click(await screen.findByRole("button",{name:c.confirmTranscript}));await waitFor(()=>expect(confirm).toHaveBeenCalledWith("run",7,"hash",expect.any(String)));expect(screen.queryByRole("button",{name:c.saveCorrection})).toBeNull();});
it("reads a pending transcript and stops after it needs confirmation",async()=>{vi.useFakeTimers();const transcript=vi.spyOn(teacherRunApi,"transcript").mockResolvedValueOnce({state:"PENDING",text:null,transcript_revision:null,transcript_sha256:null}).mockResolvedValue({state:"NEEDS_CONFIRMATION",text:"hello",transcript_revision:2,transcript_sha256:"hash"});const {unmount}=render(<TeacherRunInputs run={run()} refresh={async()=>{}} fail={vi.fn()} lifecycle={vi.fn()}/>);await vi.waitFor(()=>expect(transcript).toHaveBeenCalledTimes(1));await vi.advanceTimersByTimeAsync(2000);expect(transcript).toHaveBeenCalledTimes(2);await vi.advanceTimersByTimeAsync(12000);expect(transcript).toHaveBeenCalledTimes(2);unmount();vi.useRealTimers();});
it("reuses upload and attachment keys for the same file after a network failure and uses new keys for a new file",async()=>{const {update}=setup();const upload=vi.spyOn(uploads,"uploadFileForPurpose").mockResolvedValue("upl_secret");const attach=vi.spyOn(teacherRunApi,"attachArtwork").mockRejectedValueOnce(new BackendApiError("offline","NETWORK_ERROR",0)).mockResolvedValue({} as never);const input=screen.getByLabelText(c.drawing);const first=new File(["x"],"a.png");fireEvent.change(input,{target:{files:[first]}});fireEvent.click(screen.getByRole("button",{name:c.upload}));await waitFor(()=>expect(attach).toHaveBeenCalledTimes(1));fireEvent.click(screen.getByRole("button",{name:c.upload}));await waitFor(()=>expect(attach).toHaveBeenCalledTimes(2));expect(attach.mock.calls[0][3]).toBe(attach.mock.calls[1][3]);expect(upload.mock.calls[0][4]?.keys).toEqual(upload.mock.calls[1][4]?.keys);expect(await screen.findByText("Đã gửi tranh. Đọc tranh xong thì mới thay được.")).toBeTruthy();expect(screen.queryByRole("button",{name:"Thay tranh"})).toBeNull();update(run({artwork_retake_available:true}));fireEvent.click(screen.getByRole("button",{name:"Thay tranh"}));fireEvent.change(screen.getByLabelText(c.drawing),{target:{files:[new File(["x"],"a.png")]}});fireEvent.click(screen.getByRole("button",{name:c.upload}));await waitFor(()=>expect(attach).toHaveBeenCalledTimes(3));expect(attach.mock.calls[2][3]).not.toBe(attach.mock.calls[1][3]);expect(upload.mock.calls[2][4]?.keys).not.toEqual(upload.mock.calls[1][4]?.keys);});
it("offers refresh after ten minutes of pending transcription and restarts polling", async () => {
  vi.useFakeTimers();
  try {
    setup(run(), { state: "PENDING", text: null, transcript_revision: null, transcript_sha256: null });
    await act(async () => { await vi.advanceTimersByTimeAsync(600_000); });
    expect(screen.getByText("Đang lâu hơn dự kiến")).toBeTruthy();
    const calls = vi.mocked(teacherRunApi.transcript).mock.calls.length;
    await act(async () => { await vi.advanceTimersByTimeAsync(15_000); });
    expect(teacherRunApi.transcript).toHaveBeenCalledTimes(calls);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: c.refresh })); });
    expect(screen.queryByText("Đang lâu hơn dự kiến")).toBeNull();
    await act(async () => { await vi.advanceTimersByTimeAsync(2_000); });
    expect(teacherRunApi.transcript).toHaveBeenCalledTimes(calls + 2);
  } finally {
    vi.useRealTimers();
  }
});

it("pauses pending transcript polling when hidden and stops on unmount",async()=>{vi.useFakeTimers();const hidden=vi.spyOn(document,"hidden","get").mockReturnValue(true);const transcript=vi.spyOn(teacherRunApi,"transcript").mockResolvedValue({state:"PENDING",text:null,transcript_revision:null,transcript_sha256:null});const {unmount}=render(<TeacherRunInputs run={run()} refresh={async()=>{}} fail={vi.fn()} lifecycle={vi.fn()}/>);await vi.waitFor(()=>expect(transcript).toHaveBeenCalledTimes(1));await vi.advanceTimersByTimeAsync(5000);expect(transcript).toHaveBeenCalledTimes(1);hidden.mockReturnValue(false);await vi.advanceTimersByTimeAsync(10000);expect(transcript.mock.calls.length).toBeGreaterThan(1);unmount();const count=transcript.mock.calls.length;await vi.advanceTimersByTimeAsync(30000);expect(transcript).toHaveBeenCalledTimes(count);vi.useRealTimers();});
it("stops transcript polling after a 404",async()=>{vi.useFakeTimers();const fail=vi.fn();const transcript=vi.spyOn(teacherRunApi,"transcript").mockResolvedValueOnce({state:"PENDING",text:null,transcript_revision:null,transcript_sha256:null}).mockRejectedValue(new BackendApiError("missing","RESOURCE_NOT_FOUND",404));const {unmount}=render(<TeacherRunInputs run={run()} refresh={async()=>{}} fail={fail} lifecycle={vi.fn()}/>);await vi.waitFor(()=>expect(transcript).toHaveBeenCalledTimes(1));await vi.advanceTimersByTimeAsync(2000);expect(fail).toHaveBeenCalledTimes(1);await vi.advanceTimersByTimeAsync(20000);expect(transcript).toHaveBeenCalledTimes(2);unmount();vi.useRealTimers();});
it("submits audio alone with its run revision",async()=>{setup();vi.spyOn(uploads,"uploadFileForPurpose").mockResolvedValue("upl_secret");const send=vi.spyOn(teacherRunApi,"idea").mockResolvedValue({} as never);fireEvent.change(screen.getByLabelText(c.audio),{target:{files:[new File(["x"],"sound.wav")]}});fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));await waitFor(()=>expect(send).toHaveBeenCalledWith("run",{expected_run_revision:4,audio_ref:"upl_secret"},expect.any(String)));});
it("submits text and audio together",async()=>{setup();vi.spyOn(uploads,"uploadFileForPurpose").mockResolvedValue("upl_secret");const send=vi.spyOn(teacherRunApi,"idea").mockResolvedValue({} as never);fireEvent.change(screen.getByLabelText(c.idea),{target:{value:" hello "}});fireEvent.change(screen.getByLabelText(c.audio),{target:{files:[new File(["x"],"sound.m4a")]}});fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));await waitFor(()=>expect(send).toHaveBeenCalledWith("run",{expected_run_revision:4,text:"hello",audio_ref:"upl_secret"},expect.any(String)));});
it("stops the pending transcript at ten minutes and permits a manual refresh",async()=>{vi.useFakeTimers();const transcript=vi.spyOn(teacherRunApi,"transcript").mockResolvedValue({state:"PENDING",text:null,transcript_revision:null,transcript_sha256:null});const {unmount}=render(<TeacherRunInputs run={run()} refresh={async()=>{}} fail={vi.fn()} lifecycle={vi.fn()}/>);await vi.waitFor(()=>expect(transcript).toHaveBeenCalledTimes(1));await vi.advanceTimersByTimeAsync(610000);const count=transcript.mock.calls.length;await vi.advanceTimersByTimeAsync(30000);expect(transcript).toHaveBeenCalledTimes(count);fireEvent.click(screen.getByRole("button",{name:c.refresh}));await vi.waitFor(()=>expect(transcript.mock.calls.length).toBe(count+1));unmount();vi.useRealTimers();});
it("refuses an oversized audio file before uploading",async()=>{const {fail}=setup();const upload=vi.spyOn(uploads,"uploadFileForPurpose");const file=new File(["x"],"sound.wav");Object.defineProperty(file,"size",{value:20_000_001});fireEvent.change(screen.getByLabelText(c.audio),{target:{files:[file]}});fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));await waitFor(()=>expect(fail).toHaveBeenCalled());expect(upload).not.toHaveBeenCalled();});
it("C9 audio retry retains upload and command keys and a new file gets new keys",async()=>{setup();const upload=vi.spyOn(uploads,"uploadFileForPurpose").mockResolvedValue("upl_secret");const send=vi.spyOn(teacherRunApi,"idea").mockRejectedValueOnce(new BackendApiError("offline","NETWORK_ERROR",0)).mockResolvedValue({} as never);const input=screen.getByLabelText(c.audio);fireEvent.change(input,{target:{files:[new File(["x"],"one.wav")]}});fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));await waitFor(()=>expect(send).toHaveBeenCalledTimes(1));await waitFor(()=>expect((screen.getByRole("button",{name:c.submitIdea}) as HTMLButtonElement).disabled).toBe(false));fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));await waitFor(()=>expect(send).toHaveBeenCalledTimes(2));expect(send.mock.calls[0][2]).toBe(send.mock.calls[1][2]);expect(upload.mock.calls[0][4]?.keys).toEqual(upload.mock.calls[1][4]?.keys);fireEvent.click(await screen.findByRole("button",{name:"G\u1eedi l\u1ea1i \u00fd t\u01b0\u1edfng"}));fireEvent.change(screen.getByLabelText(c.audio),{target:{files:[new File(["y"],"two.wav")]}});await waitFor(()=>expect((screen.getByRole("button",{name:c.submitIdea}) as HTMLButtonElement).disabled).toBe(false));fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));await waitFor(()=>expect(send).toHaveBeenCalledTimes(3));expect(send.mock.calls[2][2]).not.toBe(send.mock.calls[1][2]);expect(upload.mock.calls[2][4]?.keys).not.toEqual(upload.mock.calls[1][4]?.keys);});
it("C9 rejects an invalid audio extension before requesting an upload",async()=>{const {fail}=setup();const upload=vi.spyOn(uploads,"uploadFileForPurpose");fireEvent.change(screen.getByLabelText(c.audio),{target:{files:[new File(["x"],"audio.exe")]}});fireEvent.click(screen.getByRole("button",{name:c.submitIdea}));await waitFor(()=>expect(fail).toHaveBeenCalled());expect(upload).not.toHaveBeenCalled();});
it("C10 input uploads keep internal references away from visible and persistent surfaces",async()=>{const log=vi.spyOn(console,"log");const warn=vi.spyOn(console,"warn");const error=vi.spyOn(console,"error");setup();vi.spyOn(uploads,"uploadFileForPurpose").mockResolvedValue("upl_secret_handle");const attach=vi.spyOn(teacherRunApi,"attachArtwork").mockResolvedValue({} as never);fireEvent.change(screen.getByLabelText(c.drawing),{target:{files:[new File(["x"],"art.png")]}});fireEvent.click(screen.getByRole("button",{name:c.upload}));await waitFor(()=>expect(attach).toHaveBeenCalledTimes(1));for(const surface of [document.body.textContent ?? "",location.href,JSON.stringify(localStorage),JSON.stringify(sessionStorage),JSON.stringify(log.mock.calls),JSON.stringify(warn.mock.calls),JSON.stringify(error.mock.calls)]) expect(surface).not.toContain("upl_secret_handle");});
it("C8 abort during session creation closes the late open session and never attaches",async()=>{setup();const abort=vi.spyOn(uploads.teacherOccurrenceApi,"abortOpenUpload").mockResolvedValue({} as never);const attach=vi.spyOn(teacherRunApi,"attachArtwork");let finish!:()=>void;vi.spyOn(uploads,"uploadFileForPurpose").mockImplementation(async(_file,_id,_purpose,_media,options)=>new Promise((_resolve,reject)=>{finish=()=>{options?.onSession?.({upload_id:"open",state:"OPEN"} as never);reject(new DOMException("stopped","AbortError"));};}));fireEvent.change(screen.getByLabelText(c.drawing),{target:{files:[new File(["x"],"art.png")]}});fireEvent.click(screen.getByRole("button",{name:c.upload}));fireEvent.click(await screen.findByRole("button",{name:c.stop}));finish();await waitFor(()=>expect(abort).toHaveBeenCalledWith("open",expect.any(String)));expect(attach).not.toHaveBeenCalled();});
it("C12 correction is not offered twice for the same transcript revision",async()=>{setup(run(),{state:"NEEDS_CONFIRMATION",text:"old",transcript_revision:7,transcript_sha256:"hash",origin:"ASR"});const send=vi.spyOn(teacherRunApi,"idea").mockResolvedValue({} as never);fireEvent.change(await screen.findByLabelText(c.correction),{target:{value:"new"}});fireEvent.click(screen.getByRole("button",{name:c.saveCorrection}));await waitFor(()=>expect(send).toHaveBeenCalledTimes(1));await waitFor(()=>expect(screen.queryByRole("button",{name:c.saveCorrection})).toBeNull());});
it("C11 subject rerun refreshes and accepts a second confirmation at the new revision",async()=>{const initial=run({run_state:"SUBJECT_REVIEW",candidate:{candidate_subject:"tree",visible_features:[]},understanding_revision:3});vi.spyOn(teacherRunApi,"transcript").mockResolvedValue({state:"NONE",text:null,transcript_revision:null,transcript_sha256:null});const confirm=vi.spyOn(teacherRunApi,"confirmSubject").mockResolvedValueOnce({decision:"RERUN_REQUESTED"} as never).mockResolvedValueOnce({decision:"CONFIRMED"} as never);const refresh=vi.fn(async()=>{});const fail=vi.fn();const lifecycle=vi.fn();const view=render(<TeacherRunInputs run={initial} refresh={refresh} fail={fail} lifecycle={lifecycle}/>);fireEvent.change(screen.getByLabelText(c.subject),{target:{value:"flower"}});fireEvent.click(screen.getByRole("button",{name:c.confirmSubject}));await waitFor(()=>expect(refresh).toHaveBeenCalledTimes(1));view.rerender(<TeacherRunInputs run={{...initial,understanding_revision:4,candidate:{candidate_subject:"flower",visible_features:[]}}} refresh={refresh} fail={fail} lifecycle={lifecycle}/>);fireEvent.click(screen.getByRole("button",{name:c.confirmSubject}));await waitFor(()=>expect(confirm).toHaveBeenCalledTimes(2));expect(confirm.mock.calls[0]).toEqual(["run",3,"flower",expect.any(String)]);expect(confirm.mock.calls[1]).toEqual(["run",4,"flower",expect.any(String)]);});
it("D3 input upload keeps identifiers and storage names off visible and persistent surfaces",async()=>{const secrets=["private-upload-id","upl-private-asset","bucket-private/object-private","private-run-id","private-child-name"];const log=vi.spyOn(console,"log");const info=vi.spyOn(console,"info");const warn=vi.spyOn(console,"warn");const error=vi.spyOn(console,"error");setup(run({run_id:secrets[3],context_snapshot:{age_months:48,objectives:[],teacher_direction:"",activity_title:null,...{child_name:secrets[4],storage_name:secrets[2]}} as never}));const upload=vi.spyOn(uploads,"uploadFileForPurpose").mockImplementation(async(_f,_r,_p,_m,options)=>{options?.onSession?.({upload_id:secrets[0],state:"OPEN",storage_name:secrets[2]} as never);return secrets[1];});const attach=vi.spyOn(teacherRunApi,"attachArtwork").mockResolvedValue({asset_ref:secrets[1],storage_name:secrets[2]} as never);fireEvent.change(screen.getByLabelText(c.drawing),{target:{files:[new File(["x"],"drawing.png")]}});fireEvent.click(screen.getByRole("button",{name:c.upload}));await waitFor(()=>expect(attach).toHaveBeenCalledTimes(1));expect(upload).toHaveBeenCalled();const surfaces=[document.body.textContent??"",document.body.outerHTML,location.href,document.title,JSON.stringify(localStorage),JSON.stringify(sessionStorage),JSON.stringify(log.mock.calls),JSON.stringify(info.mock.calls),JSON.stringify(warn.mock.calls),JSON.stringify(error.mock.calls)];for(const surface of surfaces)for(const secret of secrets)expect(surface).not.toContain(secret);});
it("D7 a backend legacy parent context snapshot does not crash teacher input rendering",()=>{setup(run({run_state:"INPUT_PROCESSING",context_snapshot:{schema_version:"sketch2life.parent-context.v1",profile_revision_ref:"profile",age_months:48,interests_summary:"",topic:"art",adult_confirmed_idea:"idea"} as never}));expect(screen.getByRole("button",{name:c.confirmContext})).toBeTruthy();});

const butterfly = { candidate_subject: "cat", visible_features: ["tail"], entities: [
  { entity_id: "main", label: "cat", suggested_role: "main", suggested_included: true },
  { entity_id: "sec-1", label: "butterfly", suggested_role: "secondary", suggested_included: true },
  { entity_id: "sec-2", label: "grass", suggested_role: "secondary", suggested_included: false },
] } as TeacherRun["candidate"];

it("sends the other objects of the drawing the Teacher keeps for the story", async () => {
  setup(run({ run_state: "SUBJECT_REVIEW", candidate: butterfly, understanding_revision: 3 }));
  const confirm = vi.spyOn(teacherRunApi, "confirmSubject").mockResolvedValue({ decision: "CONFIRMED" } as never);
  expect((screen.getByRole("checkbox", { name: "butterfly" }) as HTMLInputElement).checked).toBe(true);
  expect((screen.getByRole("checkbox", { name: "grass" }) as HTMLInputElement).checked).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: c.confirmSubject }));
  await waitFor(() => expect(confirm).toHaveBeenCalledWith("run", 3, "cat", expect.any(String), [
    { entity_id: "main", label: "cat", role: "main" },
    { entity_id: "sec-1", label: "butterfly", role: "secondary" },
    { entity_id: "sec-2", label: "grass", role: "excluded" },
  ]));
});

it("keeps no more other objects than the child's age allows", async () => {
  const candidate = { ...butterfly, secondary_limit: 1, entities: [
    { entity_id: "main", label: "cat", suggested_role: "main", suggested_included: true },
    { entity_id: "sec-1", label: "butterfly", suggested_role: "secondary", suggested_included: true },
    { entity_id: "sec-2", label: "bee", suggested_role: "secondary", suggested_included: true },
  ] } as TeacherRun["candidate"];
  setup(run({ run_state: "SUBJECT_REVIEW", candidate, understanding_revision: 3 }));
  const confirm = vi.spyOn(teacherRunApi, "confirmSubject").mockResolvedValue({ decision: "CONFIRMED" } as never);
  const box = (name: string) => screen.getByRole("checkbox", { name }) as HTMLInputElement;
  expect([box("butterfly").checked, box("bee").checked, box("bee").disabled]).toEqual([true, false, true]);
  expect(screen.getByText(c.othersLimit(1, 1))).toBeTruthy();
  fireEvent.click(box("butterfly"));
  fireEvent.click(box("bee"));
  expect([box("butterfly").checked, box("butterfly").disabled, box("bee").checked]).toEqual([false, true, true]);
  fireEvent.click(screen.getByRole("button", { name: c.confirmSubject }));
  await waitFor(() => expect(confirm).toHaveBeenCalledWith("run", 3, "cat", expect.any(String), [
    { entity_id: "main", label: "cat", role: "main" },
    { entity_id: "sec-1", label: "butterfly", role: "excluded" },
    { entity_id: "sec-2", label: "bee", role: "secondary" },
  ]));
});

it("warns about a possible subject mismatch and clears it when the teacher corrects the subject", () => {
  setup(run({run_state: "SUBJECT_REVIEW", candidate: {candidate_subject: "dog", visible_features: []}, understanding_revision: 3, lesson_pin_snapshot: {drawing_subject: "fish"}}));
  expect(screen.getByText(/fish/)).toBeTruthy();
  fireEvent.change(screen.getByLabelText(c.subject), {target: {value: "fish"}});
  expect(screen.queryByText(/fish/)).toBeNull();
});
it("sends the ready-script choice with the context confirmation",async()=>{setup(run({run_state:"PREPARATION_REVIEW"}));const confirm=vi.spyOn(teacherRunApi,"confirmContext").mockResolvedValue({} as never);fireEvent.click(screen.getByRole("radio",{name:c.scriptReady}));fireEvent.click(screen.getByRole("button",{name:c.confirmContext}));await waitFor(()=>expect(confirm).toHaveBeenCalledWith("run",2,"abc",expect.any(String),"READY"));});
