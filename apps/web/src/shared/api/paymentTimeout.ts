// Checking or cancelling a VNPay invoice makes the backend wait for the gateway
// (SKETCH2LIFE_BILLING_PROVIDER_TIMEOUT_SECONDS, at most 60). The browser has to outlast it.
export const PAYMENT_PROVIDER_REQUEST_TIMEOUT_MS = 70_000;
