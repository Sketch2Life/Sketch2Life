import React from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ParentCapabilityState } from '../../application/ports/ParentCapabilityPorts';
import {
  canResumeInvoicePayment,
  enabledQuotaProviders,
  getOpenParentInvoice,
  invoicePaymentAttempt,
  paymentAttemptExpired,
  type ParentPaymentMessage,
  type ParentPaymentProvider,
} from '../../application/parentQuota';
import type {
  ParentQuotaGrant,
  ParentQuotaInvoice,
  ParentQuotaPaymentSettings,
  ParentQuotaProduct,
  ParentVideoQuota,
} from '../../domain/types';
import { Card, Notice, PrimaryButton, ScreenFrame, SecondaryButton, SectionTitle, TextButton, palette } from '../components/ui';

type Props = {
  capability: ParentCapabilityState;
  quota: ParentVideoQuota | null;
  products: ParentQuotaProduct[];
  invoices: ParentQuotaInvoice[];
  paymentSettings: ParentQuotaPaymentSettings | null;
  loading: boolean;
  checkoutBusy: boolean;
  actionInvoiceId: string;
  error: string;
  paymentStatus: ParentPaymentMessage | null;
  now: number;
  reconcileSecondsRemaining: (invoiceId: string) => number;
  onLoad: () => void;
  onCheckout: (productId: string, provider: ParentPaymentProvider) => void;
  onResumePayment: (invoiceId: string, url: string) => void;
  onReconcile: (invoiceId: string) => void;
  onCancel: (invoiceId: string) => void;
  onBack: () => void;
};

/**
 * FEAT-104: the family's video units and, only for the providers the server enables, buying more. Units are
 * added only after the provider has confirmed the payment to the server.
 */
export function QuotaScreen(props: Props): React.JSX.Element {
  const {
    quota, products, invoices, paymentSettings, loading, checkoutBusy, actionInvoiceId, error,
    paymentStatus, now, reconcileSecondsRemaining, onLoad, onCheckout, onResumePayment,
    onReconcile, onCancel, onBack,
  } = props;

  if (props.capability.state === 'unavailable') {
    return <ScreenFrame title="Lượt tạo video" onBack={onBack} safeAreaEdges={['top', 'right', 'left']} contentCentered>
      <View style={styles.stateCard}>
        <View style={styles.stateIcon}><Ionicons name="videocam-outline" size={24} color={palette.violet} accessible={false} /></View>
        <Text style={styles.stateTitle}>Lượt sử dụng chưa khả dụng</Text>
      </View>
    </ScreenFrame>;
  }

  const openInvoice = getOpenParentInvoice(invoices);
  const openAttempt = openInvoice ? invoicePaymentAttempt(openInvoice) : undefined;
  const openExpired = paymentAttemptExpired(openAttempt?.expires_at ?? null, now);
  const openLink = openInvoice && canResumeInvoicePayment(openInvoice, now) ? openAttempt?.checkout_url : null;
  const providers = paymentSettings ? enabledQuotaProviders(paymentSettings) : [];
  const sandboxOnly = providers.length > 0 && providers.every((item) => item.sandbox);
  const usedRatio = quota && quota.granted_units > 0
    ? Math.max(0, Math.min(100, (quota.used_units / quota.granted_units) * 100))
    : 0;

  return (
    <ScreenFrame title="Lượt tạo video" onBack={onBack} safeAreaEdges={['top', 'right', 'left']}>
      {error ? <Notice text={error} tone="error" /> : null}
      {paymentStatus ? (
        <Text accessibilityRole="alert" style={[styles.paymentMessage, paymentStatus.kind === 'success' ? styles.paymentSuccess : paymentStatus.kind === 'failure' ? styles.paymentFailure : styles.paymentPending]}>{paymentStatus.text}</Text>
      ) : null}

      <Card style={styles.card}>
        <View style={styles.cardHeading}><View style={styles.headingIcon}><Ionicons name="videocam-outline" size={20} color={palette.violet} /></View><View style={styles.flex}><Text style={styles.headingTitle}>Số dư lượt video</Text><Text style={styles.helper}>Lượt tạo video của bạn</Text></View></View>
        {loading && !quota ? (
          <View style={styles.loadingState}><ActivityIndicator color={palette.violet} /><Text style={styles.helper}>Đang tải số liệu…</Text></View>
        ) : quota ? (
          <>
            <View style={styles.totalPanel}>
              <View style={styles.totalValueRow}>
                <Text style={styles.totalValue}>{number(quota.available_units)}</Text>
                <Text style={styles.totalUnit}>lượt còn lại</Text>
              </View>
              <View accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: Math.round(usedRatio) }} style={styles.track}>
                <View style={[styles.progress, { width: `${usedRatio}%` }]} />
              </View>
              <View style={styles.usageRow}><Text style={styles.helper}>Đã dùng {number(quota.used_units)} lượt</Text><Text style={styles.helper}>Tổng {number(quota.granted_units)} lượt</Text></View>
            </View>
            {quota.grants.length ? <Text style={styles.listHeading}>Chi tiết số dư</Text> : null}
            {quota.grants.map((grant) => (
              <View key={grant.grant_id} style={styles.grantRow}>
                <View style={styles.flex}>
                  <Text style={styles.rowTitle}>{grantName(grant)}</Text>
                  <Text style={styles.helper}>{grantEnd(grant)}</Text>
                </View>
                <Text style={styles.rowValue}>{number(grant.available)} / {number(grant.units)}</Text>
              </View>
            ))}
          </>
        ) : !error ? <Text style={styles.helper}>Chưa có số liệu để hiển thị.</Text> : null}
        <TextButton label="Cập nhật số liệu" disabled={loading} onPress={onLoad} />
      </Card>

      {openInvoice ? (
        <Card style={styles.pendingCard}>
          <View style={styles.pendingHeading}><Ionicons name="alert-circle-outline" size={22} color="#85600E" /><Text style={styles.pendingTitle}>{openLink ? 'Có hóa đơn đang chờ thanh toán' : openExpired ? 'Liên kết đã hết hạn' : 'Đang chờ xác nhận giao dịch'}</Text></View>
          <Text style={styles.bodyText}>{pendingCopy(openInvoice, openExpired, Boolean(openLink))}</Text>
          {openLink ? <PrimaryButton label="Mở lại thanh toán" disabled={Boolean(actionInvoiceId)} onPress={() => onResumePayment(openInvoice.invoice_id, openLink)} /> : null}
          <SecondaryButton
            label={actionInvoiceId === openInvoice.invoice_id ? 'Đang kiểm tra…' : reconcileLabel(reconcileSecondsRemaining(openInvoice.invoice_id))}
            disabled={Boolean(actionInvoiceId) || reconcileSecondsRemaining(openInvoice.invoice_id) > 0}
            onPress={() => onReconcile(openInvoice.invoice_id)}
          />
          {openInvoice.provider === 'VNPAY' && openExpired ? <TextButton label="Hủy đơn đã hết hạn" disabled={Boolean(actionInvoiceId)} onPress={() => onCancel(openInvoice.invoice_id)} /> : null}
        </Card>
      ) : null}

      {products.length ? (
        <Card style={styles.card}>
          <SectionTitle>Mua thêm lượt</SectionTitle>
          {sandboxOnly ? <Text style={styles.helper}>Chạy thử (sandbox), không thu tiền thật.</Text> : null}
          {providers.length === 0 ? <Text style={styles.helper}>Thanh toán chưa khả dụng.</Text> : null}
          {providers.length && openInvoice ? <Text style={styles.helper}>Vui lòng xử lý hóa đơn đang chờ trước khi mua thêm.</Text> : null}
          {products.map((product) => (
            <View key={product.product_id} style={styles.product}>
              <View style={styles.productHeading}>
                <View style={styles.flex}>
                  <Text style={styles.rowTitle}>{product.display_name}</Text>
                  <Text style={styles.helper}>{number(product.units)} lượt · {product.offer_kind === 'MONTHLY' ? 'theo tháng, trả từng kỳ' : 'dùng đến khi hết'}</Text>
                </View>
                <Text style={styles.rowValue}>{money(product.amount_vnd)}</Text>
              </View>
              {providers.map(({ provider, sandbox }) => (
                <SecondaryButton
                  key={provider}
                  label={`Thanh toán ${providerName(provider)}${sandbox && !sandboxOnly ? ' (sandbox)' : ''}`}
                  disabled={checkoutBusy || Boolean(openInvoice)}
                  onPress={() => onCheckout(product.product_id, provider)}
                />
              ))}
            </View>
          ))}
        </Card>
      ) : null}

      {invoices.length ? (
        <Card style={styles.card}>
          <SectionTitle>Hóa đơn gần đây</SectionTitle>
          {invoices.map((invoice, index) => {
            const attempt = invoicePaymentAttempt(invoice);
            const remaining = reconcileSecondsRemaining(invoice.invoice_id);
            // The open invoice has its actions in the card above.
            const checkable = invoice.provider === 'VNPAY' && invoice.state === 'PENDING' && invoice.invoice_id !== openInvoice?.invoice_id;
            return (
              <View key={`${invoice.invoice_id}-${index}`} style={styles.invoice}>
                <View style={styles.row}>
                  <View style={styles.flex}>
                    <Text style={styles.rowTitle}>{number(invoice.units)} lượt · {money(invoice.amount_vnd)}</Text>
                    <Text style={styles.helper}>{providerName(invoice.provider)}{invoice.created_at ? ` · ${formatDate(invoice.created_at)}` : ''}</Text>
                  </View>
                  <Text style={styles.state}>{invoiceStateLabel(invoice, attempt, now)}</Text>
                </View>
                {checkable ? (
                  <TextButton
                    label={actionInvoiceId === invoice.invoice_id ? 'Đang kiểm tra…' : reconcileLabel(remaining)}
                    disabled={Boolean(actionInvoiceId) || remaining > 0}
                    onPress={() => onReconcile(invoice.invoice_id)}
                  />
                ) : null}
              </View>
            );
          })}
        </Card>
      ) : null}
    </ScreenFrame>
  );
}

function grantName(grant: ParentQuotaGrant): string {
  if (grant.kind === 'INCLUDED') return 'Lượt hằng tháng';
  if (grant.kind === 'TOP_UP') return 'Lượt mua thêm';
  return 'Lượt được cấp';
}

function grantEnd(grant: ParentQuotaGrant): string {
  if (grant.expires_at) return `Hết hạn ${formatDate(grant.expires_at)}`;
  return grant.period ? `Kỳ ${grant.period}` : 'Không hết hạn';
}

function pendingCopy(invoice: ParentQuotaInvoice, expired: boolean, hasLink: boolean): string {
  if (hasLink) return `Thanh toán qua ${providerName(invoice.provider)}. Lượt chỉ được cộng sau khi cổng xác nhận.`;
  if (expired) return 'Chưa có kết quả cuối. Hãy kiểm tra trạng thái trước khi thanh toán lại.';
  return 'Đóng trang thanh toán không hủy hóa đơn. Hãy kiểm tra trạng thái.';
}

function invoiceStateLabel(invoice: ParentQuotaInvoice, attempt: ParentQuotaInvoice['attempts'][number] | undefined, now: number): string {
  if (invoice.state === 'PAID') return 'Đã thanh toán';
  if (invoice.state === 'FAILED') return 'Thất bại';
  if (invoice.state === 'CANCELED') return 'Đã hủy';
  if (invoice.provider !== 'VNPAY') return 'Không còn hỗ trợ';
  if (attempt?.state === 'UNKNOWN') return 'Đang đối soát';
  if (attempt?.expires_at && paymentAttemptExpired(attempt.expires_at, now)) return 'Chờ xác minh';
  return 'Chờ thanh toán';
}

function reconcileLabel(seconds: number): string {
  if (seconds <= 0) return 'Kiểm tra trạng thái';
  return `Kiểm tra lại sau ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

function providerName(provider: string): string {
  if (provider === 'VNPAY') return 'VNPay';
  return 'cổng thanh toán';
}

function number(value: number): string { return new Intl.NumberFormat('vi-VN').format(value); }
function money(value: number): string { return `${number(value)} ₫`; }
function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleDateString('vi-VN');
}

const styles = StyleSheet.create({
  card: { gap: 15, backgroundColor: palette.white, borderRadius: 20, padding: 20, shadowColor: '#281451', shadowOffset: { width: 0, height: 4 }, shadowOpacity: 0.07, shadowRadius: 12, elevation: 2 },
  cardHeading: { alignItems: 'center', flexDirection: 'row', gap: 12 },
  headingIcon: { alignItems: 'center', justifyContent: 'center', width: 42, height: 42, borderRadius: 12, backgroundColor: palette.lavender },
  headingTitle: { color: palette.ink, fontSize: 17, lineHeight: 23, fontWeight: '800' },
  pendingCard: { gap: 12, backgroundColor: '#FFF8E7', borderColor: '#F0D99E', borderWidth: 1, borderRadius: 20, padding: 20 },
  pendingHeading: { flexDirection: 'row', alignItems: 'center', gap: 9 },
  pendingTitle: { color: '#674B0A', flex: 1, fontSize: 15, lineHeight: 21, fontWeight: '800' },
  bodyText: { color: palette.muted, fontSize: 13, lineHeight: 19 },
  totalPanel: { gap: 10, backgroundColor: '#F8F3FF', borderRadius: 12, padding: 16 },
  totalValueRow: { flexDirection: 'row', alignItems: 'baseline', gap: 8 },
  totalValue: { color: '#4F1C86', fontSize: 40, lineHeight: 46, fontWeight: '900', fontVariant: ['tabular-nums'] },
  totalUnit: { color: palette.ink, fontSize: 14, lineHeight: 19, fontWeight: '800' },
  track: { height: 8, borderRadius: 999, backgroundColor: palette.lavender, overflow: 'hidden' },
  progress: { height: '100%', borderRadius: 999, backgroundColor: palette.violet },
  usageRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 5 },
  listHeading: { color: palette.ink, fontSize: 14, fontWeight: '800', lineHeight: 20 },
  grantRow: { flexDirection: 'row', alignItems: 'center', gap: 10, borderTopWidth: 1, borderTopColor: palette.line, paddingTop: 12 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  flex: { flex: 1, minWidth: 0, gap: 2 },
  rowTitle: { color: palette.ink, fontSize: 14, lineHeight: 19, fontWeight: '700' },
  rowValue: { color: '#4F1C86', fontSize: 14, lineHeight: 19, fontWeight: '800', fontVariant: ['tabular-nums'] },
  helper: { color: palette.muted, fontSize: 13, lineHeight: 18, flexShrink: 1 },
  loadingState: { minHeight: 80, alignItems: 'center', justifyContent: 'center', gap: 8 },
  product: { gap: 12, paddingTop: 14, borderTopWidth: 1, borderTopColor: palette.line },
  productHeading: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  invoice: { gap: 8, paddingTop: 14, borderTopWidth: 1, borderTopColor: palette.line },
  state: { color: palette.muted, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  paymentMessage: { padding: 12, borderRadius: 12, fontSize: 13, lineHeight: 19, fontWeight: '700' },
  paymentSuccess: { color: '#1C6A47', backgroundColor: '#E5F7EC' },
  paymentFailure: { color: '#9A3535', backgroundColor: '#FFF0EE' },
  paymentPending: { color: '#72530D', backgroundColor: '#FFF3D1' },
  stateCard: { alignItems: 'center', gap: 10, paddingHorizontal: 24, paddingVertical: 26, borderRadius: 20, backgroundColor: palette.white, borderWidth: 1.2, borderColor: palette.line },
  stateIcon: { width: 58, height: 58, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: palette.lavender },
  stateTitle: { color: palette.ink, fontSize: 19, lineHeight: 25, fontWeight: '800', textAlign: 'center' },
});
