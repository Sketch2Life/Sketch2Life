import { selectOf } from "../../../../shared/ui/selectTestHelpers";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { capacityService } from "../services/capacityService";
import { AdminBe1Error, adminBe1Request } from "../services/be1Client";
import { managerBusinessService } from "../services/managerBusinessService";
import { SchoolBillingPage, SchoolQuotaPage } from "../pages/QuotaBillingPages";

vi.mock("../services/be1Client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../services/be1Client")>();
  return { ...actual, adminBe1Request: vi.fn() };
});

const organization = {
  contract: "Be1OrganizationV1" as const,
  organization_id: "org-qa",
  display_name: "Trường kiểm thử",
};

function pendingInvoice(overrides: Record<string, unknown> = {}) {
  return {
    invoice_id: "invoice-pending-1",
    units: 100,
    amount_vnd: 100000,
    state: "PENDING",
    provider: "VNPAY",
    payment_mode: "MANUAL",
    created_at: null,
    attempts: [{ provider: "VNPAY", state: "UNKNOWN", checkout_url: null, expires_at: null }],
    ...overrides,
  };
}

function mockInitialLoad(
  request: ReturnType<typeof vi.mocked<typeof adminBe1Request>>,
  invoices: unknown[],
  allocations: unknown[] = [],
  teachers: unknown[] = [],
) {
  request
    .mockResolvedValueOnce({ owner_kind: "ORGANIZATION", available_units: 8, granted_units: 10, used_units: 2, grants: [], allocation: { allocated_unused_units: 0, available_school_units: 8, teachers: [] } } as never)
    .mockResolvedValueOnce({ items: [{ product_id: "product-1", offer_id: "offer-1", version: 1, display_name: "Gói mua thêm", offer_kind: "TOP_UP", cycle_months: null, units: 100, amount_vnd: 100000, active: true }] } as never)
    .mockResolvedValueOnce({ items: invoices, total: invoices.length } as never)
    .mockResolvedValueOnce({ items: allocations, total: allocations.length } as never)
    .mockResolvedValueOnce({ items: teachers } as never)
    .mockResolvedValueOnce({ real_payments_enabled: true, vnpay_checkout_enabled: true, vnpay_sandbox_enabled: true, monthly_auto_renew_enabled: false } as never);
}

function mockOrganization() {
  vi.spyOn(managerBusinessService, "organization").mockResolvedValue(organization);
}

afterEach(() => {
  cleanup();
  window.history.replaceState({}, "", "/");
  window.sessionStorage.clear();
  vi.restoreAllMocks();
});

describe("School billing payment lifecycle", () => {
  it("shows historical MoMo invoices without offering MoMo checkout", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, [pendingInvoice({
      provider: "MOMO",
      attempts: [{ provider: "MOMO", state: "OPEN", checkout_url: "https://example.test/legacy", expires_at: null }],
    })]);

    render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);

    const history = await screen.findByRole("cell", { name: "MoMo" });
    expect(history.closest("tr")?.textContent).toContain("Chờ thanh toán");
    expect(screen.queryByRole("button", { name: /MoMo|Kiểm tra trạng thái/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Mở lại thanh toán/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Thanh toán VNPay" })).toHaveProperty("disabled", false);
  });

  it("explains scheduled renewal without exposing the English billing term", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, []);
    const { container } = render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);

    expect(await screen.findByText(/tự động gia hạn chỉ mở khi cổng thanh toán hỗ trợ tính năng này/)).toBeTruthy();
    expect(container.textContent).not.toContain("recurring");
  });

  it("uses the Teacher candidate name and masked-email labels for selects and allocation rows", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, [], [
      { allocation_id: "allocation-1", teacher_ref: "teacher-ccOMFV", available_units: 3, active: true, revision: 1, updated_at: null },
      { allocation_id: "allocation-2", teacher_ref: "teacher-dd2PQR", available_units: 2, active: true, revision: 1, updated_at: null, display_name: null, email_masked: "ma***@school.test" },
      { allocation_id: "allocation-3", teacher_ref: "teacher-ee3STU", available_units: 1, active: false, revision: 1, updated_at: null },
    ], [
      { teacher_ref: "teacher-ccOMFV", label: "ignored", display_name: "Cô Lan", email_masked: "l***@school.test" },
      { teacher_ref: "teacher-dd2PQR", label: "ignored", display_name: null, email_masked: "ma***@school.test" },
    ]);

    render(<MemoryRouter><SchoolQuotaPage /></MemoryRouter>);

    expect(await screen.findByText("Cô Lan · l***@school.test", { selector: "strong" })).toBeTruthy();
    expect(screen.getByText("ma***@school.test", { selector: "strong" })).toBeTruthy();
    expect(screen.getByText("Giáo viên chưa có tên hiển thị", { selector: "strong" })).toBeTruthy();
    expect(Array.from(selectOf(screen.getByLabelText("Giáo viên")).options).find((option) => option.textContent === "Cô Lan · l***@school.test")).toHaveProperty("value", "teacher-ccOMFV");
    expect(screen.queryByText(/ccOMFV|dd2PQR/)).toBeNull();
  });

  it("keeps an unresolved invoice open, explains that closing checkout does not cancel it, and blocks a duplicate purchase", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, [pendingInvoice()]);

    render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);

    expect(await screen.findByText("Đang đối soát")).toBeTruthy();
    expect((await screen.findByRole("alert")).textContent).toContain("Đóng trang thanh toán không hủy hóa đơn");
    expect(screen.getByRole("button", { name: "Thanh toán VNPay" })).toHaveProperty("disabled", true);
    expect(screen.getByRole("button", { name: "Kiểm tra với cổng" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Mở lại thanh toán/ })).toBeNull();
  });

  it("offers the original checkout link again while it is still valid", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, [pendingInvoice({ attempts: [{ provider: "VNPAY", state: "OPEN", checkout_url: "https://sandbox.vnpayment.vn/checkout/one", expires_at: new Date(Date.now() + 5 * 60_000).toISOString() }] })]);

    render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);

    const resume = await screen.findByRole("link", { name: /Mở lại thanh toán/ });
    expect(resume.getAttribute("href")).toBe("https://sandbox.vnpayment.vn/checkout/one");
    expect(resume.getAttribute("target")).toBe("_blank");
    expect(screen.getByRole("button", { name: "Thanh toán VNPay" })).toHaveProperty("disabled", true);
  });

  it("prioritizes a live checkout over an older expired invoice", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, [
      pendingInvoice({ attempts: [{ provider: "VNPAY", state: "OPEN", checkout_url: null, expires_at: new Date(Date.now() - 1000).toISOString() }] }),
      pendingInvoice({ invoice_id: "invoice-new", attempts: [{ provider: "VNPAY", state: "OPEN", checkout_url: "https://sandbox.vnpayment.vn/checkout/new", expires_at: new Date(Date.now() + 60_000).toISOString() }] }),
    ]);
    render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);
    expect(await screen.findByText("Có hóa đơn đang chờ thanh toán")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Thanh toán VNPay" })).toHaveProperty("disabled", true);
  });

  it("reconciles the invoice with the provider and tells the manager when a fresh order is safe", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, [pendingInvoice({ attempts: [{ provider: "VNPAY", state: "OPEN", checkout_url: null, expires_at: new Date(Date.now() + 60000).toISOString() }] })]);
    request.mockResolvedValueOnce({ invoice_id: "invoice-pending-1", state: "FAILED", reconciled: true } as never);
    mockInitialLoad(request, [pendingInvoice({ state: "FAILED" })]);

    render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);
    fireEvent.click(await screen.findByRole("button", { name: "Kiểm tra trạng thái" }));

    expect(await screen.findByText("Cổng xác nhận giao dịch đã hết hạn hoặc thất bại. Bạn có thể tạo đơn thanh toán mới.")).toBeTruthy();
    await waitFor(() => expect(request).toHaveBeenCalledWith(
      "/organizations/org-qa/video-quota/invoices/invoice-pending-1/reconcile",
      { method: "POST", signal: expect.any(AbortSignal) },
    ));
    expect(screen.getByRole("button", { name: "Thanh toán VNPay" })).toHaveProperty("disabled", false);
  });

  it("keeps an expired invoice unverified and explains a failed VNPay signature check without implying failure", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, [pendingInvoice({ provider: "VNPAY", attempts: [{ provider: "VNPAY", state: "OPEN", checkout_url: "https://sandbox.vnpayment.vn/expired", expires_at: new Date(Date.now() - 1000).toISOString() }] })]);
    request.mockRejectedValueOnce(new AdminBe1Error("Request failed", 502, "VNPAY_QUERY_RESPONSE_SIGNATURE_INVALID"));

    render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);

    expect(await screen.findByText("Hết hạn")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText("Liên kết đã hết hạn · chờ xác minh giao dịch")).toBeNull();
    const cancel = await screen.findByRole("button", { name: "Hủy đơn" });
    expect(screen.queryByRole("button", { name: "Kiểm tra trạng thái" })).toBeNull();
    expect(screen.queryByText(/Liên kết hết hạn lúc/)).toBeNull();
    fireEvent.click(cancel);

    expect(await screen.findByText("Chưa xác minh được với VNPay. Đơn chưa được hủy.")).toBeTruthy();
    expect(screen.getAllByRole("status")).toHaveLength(1);
    expect(screen.getByRole("status").closest("tr")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
    await waitFor(() => expect(cancel).toHaveProperty("disabled", false));
    expect(screen.getByRole("button", { name: "Thanh toán VNPay" })).toHaveProperty("disabled", false);
  });

  it("lets the manager cancel an expired VNPay invoice and start a new one", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    mockInitialLoad(request, [pendingInvoice({
      provider: "VNPAY",
      attempts: [{ provider: "VNPAY", state: "OPEN", checkout_url: "https://sandbox.vnpayment.vn/expired", expires_at: new Date(Date.now() - 1000).toISOString() }],
    })]);
    let finishCancel = () => {};
    request.mockImplementationOnce(() => new Promise((resolve) => {
      finishCancel = () => resolve({ invoice_id: "invoice-pending-1", state: "CANCELED", canceled: true, reconciled: true } as never);
    }));
    mockInitialLoad(request, [pendingInvoice({
      provider: "VNPAY",
      state: "CANCELED",
      attempts: [{ provider: "VNPAY", state: "CANCELED", checkout_url: null, expires_at: new Date(Date.now() - 1000).toISOString() }],
    })]);

    render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);
    fireEvent.click(await screen.findByRole("button", { name: "Hủy đơn" }));
    expect(screen.getByRole("button", { name: "Đang xử lý…" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Đang kiểm tra…" })).toBeNull();
    finishCancel();

    expect(await screen.findByText("Đã hủy đơn.")).toBeTruthy();
    await waitFor(() => expect(request).toHaveBeenCalledWith(
      "/organizations/org-qa/video-quota/invoices/invoice-pending-1/cancel",
      { method: "POST", signal: expect.any(AbortSignal) },
    ));
    expect(screen.getByRole("button", { name: "Thanh toán VNPay" })).toHaveProperty("disabled", false);
  });

  it("checks the returned invoice until a verified success appears after payment", async () => {
    mockOrganization();
    const request = vi.mocked(adminBe1Request);
    window.history.replaceState({}, "", "/school/billing?invoice=invoice-pending-1");
    mockInitialLoad(request, [pendingInvoice()]);
    request.mockResolvedValueOnce({ items: [pendingInvoice({ state: "PAID", attempts: [{ provider: "VNPAY", state: "PAID", checkout_url: null, expires_at: null }] })], total: 1 } as never);

    render(<MemoryRouter><SchoolBillingPage /></MemoryRouter>);

    expect(await screen.findByText("Thanh toán đã được xác nhận; hạn mức đã được cộng vào số dư trường.")).toBeTruthy();
    await waitFor(() => expect(window.location.search).toBe("") );
    expect(request).toHaveBeenCalledWith("/organizations/org-qa/video-quota/invoices?limit=50");
  });
});


it("routes a capacity return to the capacity page with its invoice", async () => {
  window.history.replaceState({}, "", "/school/billing?invoice=capacity-invoice");
  mockOrganization();
  const request = vi.mocked(adminBe1Request);
  request.mockReset();
  mockInitialLoad(request, []);
  request.mockResolvedValue({ items: [], total: 0 } as never);
  vi.spyOn(capacityService, "purchases").mockResolvedValue([{ invoice_id: "capacity-invoice",
    kind: "ADDON", state: "PENDING", provider: "VNPAY", units: 1, amount_vnd: 5000, activated: false, attempts: [] }]);
  function Location() { const location = useLocation(); return <div data-testid="route">{location.pathname + location.search}</div>; }
  render(<MemoryRouter initialEntries={["/school/billing?invoice=capacity-invoice"]}><SchoolBillingPage /><Location /></MemoryRouter>);
  await waitFor(() => expect(screen.getByTestId("route").textContent).toBe("/school/capacity?invoice=capacity-invoice"));
  expect(capacityService.purchases).toHaveBeenCalledWith("org-qa", "capacity-invoice");
});
