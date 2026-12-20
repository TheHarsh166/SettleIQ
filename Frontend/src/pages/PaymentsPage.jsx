import { useCallback, useEffect, useMemo, useState } from "react";
import { createPayment, fetchPaymentsPageData } from "../api/client.js";

const DEMO_PAYMENTS = [
  {
    id: "payu_9948210472",
    ref: "ORD-2026-90412",
    amount: 48500.0,
    currency: "INR",
    status: "Captured",
    gateway: "PayU",
    createdAt: "Dec 20, 2026 · 05:42 IST",
    dateGroup: "today",
    method: "UPI · Collect",
    mihpayid: "403993715532018412",
    customer: "ops-buyer@acmeretail.in",
    attempts: [
      {
        title: "Attempt #1 · PayU UPI Intent",
        time: "05:42:11 IST",
        result: "Captured",
        tone: "success",
        detail: "Gateway ref 403993715532018412 · 200 OK",
      },
    ],
    history: [
      { label: "Captured & queued for settlement", time: "Dec 20, 2026 · 05:42:14 IST", tone: "success" },
      { label: "Authorized by NPCI UPI switch", time: "Dec 20, 2026 · 05:42:12 IST", tone: "teal" },
      { label: "Payment initiated via PayU Test Mode", time: "Dec 20, 2026 · 05:42:08 IST", tone: "neutral" },
    ],
  },
  {
    id: "payu_9948210389",
    ref: "ORD-2026-90409",
    amount: 12999.0,
    currency: "INR",
    status: "Pending",
    gateway: "PayU",
    createdAt: "Dec 20, 2026 · 05:18 IST",
    dateGroup: "today",
    method: "NetBanking · HDFC",
    mihpayid: "403993715532018389",
    customer: "procurement@bharatmart.in",
    attempts: [
      {
        title: "Attempt #1 · PayU NetBanking",
        time: "05:18:04 IST",
        result: "Awaiting bank callback",
        tone: "warning",
        detail: "Redirect completed, webhook pending",
      },
    ],
    history: [
      { label: "Pending bank confirmation", time: "Dec 20, 2026 · 05:18:20 IST", tone: "warning" },
      { label: "Payment initiated via PayU Test Mode", time: "Dec 20, 2026 · 05:18:02 IST", tone: "neutral" },
    ],
  },
  {
    id: "payu_9948209941",
    ref: "ORD-2026-90398",
    amount: 148200.0,
    currency: "INR",
    status: "Captured",
    gateway: "PayU",
    createdAt: "Dec 19, 2026 · 19:24 IST",
    dateGroup: "7d",
    method: "Card · Visa Corporate",
    mihpayid: "403993715532017941",
    customer: "ap@induslogistics.in",
    attempts: [
      {
        title: "Attempt #2 · PayU 3DS2",
        time: "19:24:40 IST",
        result: "Captured",
        tone: "success",
        detail: "Auth code 842910 · 3DS verified",
      },
      {
        title: "Attempt #1 · PayU 3DS2",
        time: "19:23:51 IST",
        result: "Timed out",
        tone: "danger",
        detail: "Issuer ACS timeout after 30s",
      },
    ],
    history: [
      { label: "Captured via PayU", time: "Dec 19, 2026 · 19:24:42 IST", tone: "success" },
      { label: "Retry initiated by customer", time: "Dec 19, 2026 · 19:24:10 IST", tone: "teal" },
      { label: "First attempt timed out", time: "Dec 19, 2026 · 19:23:51 IST", tone: "danger" },
    ],
  },
  {
    id: "payu_9948209710",
    ref: "ORD-2026-90381",
    amount: 7850.0,
    currency: "INR",
    status: "Failed",
    gateway: "PayU",
    createdAt: "Dec 19, 2026 · 16:05 IST",
    dateGroup: "7d",
    method: "Card · Mastercard",
    mihpayid: "403993715532017710",
    customer: "billing@kaveritextiles.com",
    attempts: [
      {
        title: "Attempt #1 · PayU Card",
        time: "16:05:12 IST",
        result: "Declined (E308)",
        tone: "danger",
        detail: "Insufficient funds reported by issuer",
      },
    ],
    history: [
      { label: "Marked failed by PayU", time: "Dec 19, 2026 · 16:05:13 IST", tone: "danger" },
      { label: "Payment initiated via PayU Test Mode", time: "Dec 19, 2026 · 16:05:01 IST", tone: "neutral" },
    ],
  },
  {
    id: "payu_9948209402",
    ref: "ORD-2026-90364",
    amount: 24500.0,
    currency: "INR",
    status: "Refunded",
    gateway: "PayU",
    createdAt: "Dec 18, 2026 · 14:11 IST",
    dateGroup: "7d",
    method: "UPI · QR",
    mihpayid: "403993715532017402",
    customer: "orders@deccanfoods.in",
    attempts: [
      {
        title: "Refund #1 · PayU Instant Refund",
        time: "Dec 19 · 09:15 IST",
        result: "Refunded",
        tone: "neutral",
        detail: "Full ₹24,500.00 reversed",
      },
      {
        title: "Attempt #1 · PayU UPI QR",
        time: "Dec 18 · 14:11 IST",
        result: "Captured",
        tone: "success",
        detail: "UTR 635219847102",
      },
    ],
    history: [
      { label: "Full refund settled", time: "Dec 19, 2026 · 09:15:00 IST", tone: "neutral" },
      { label: "Captured via PayU", time: "Dec 18, 2026 · 14:11:30 IST", tone: "success" },
    ],
  },
  {
    id: "payu_9948208815",
    ref: "ORD-2026-90312",
    amount: 64500.0,
    currency: "INR",
    status: "Captured",
    gateway: "PayU",
    createdAt: "Dec 16, 2026 · 11:30 IST",
    dateGroup: "7d",
    method: "NetBanking · ICICI",
    mihpayid: "403993715532016815",
    customer: "treasury@zenithinfra.in",
    attempts: [
      {
        title: "Attempt #1 · PayU NetBanking",
        time: "11:30:22 IST",
        result: "Captured",
        tone: "success",
        detail: "Bank ref ICIC8841209",
      },
    ],
    history: [
      { label: "Captured & reconciled", time: "Dec 16, 2026 · 11:30:24 IST", tone: "success" },
      { label: "Payment initiated via PayU Test Mode", time: "Dec 16, 2026 · 11:30:05 IST", tone: "neutral" },
    ],
  },
  {
    id: "pay_QxT4k82LmN",
    ref: "ORD-2026-89941",
    amount: 32500.0,
    currency: "INR",
    status: "Captured",
    gateway: "Razorpay",
    createdAt: "Dec 12, 2026 · 08:45 IST",
    dateGroup: "30d",
    method: "UPI · Intent",
    mihpayid: "rzp_ref_8812041",
    customer: "accounts@sunrisechem.in",
    attempts: [
      {
        title: "Attempt #1 · Razorpay UPI",
        time: "08:45:10 IST",
        result: "Captured",
        tone: "success",
        detail: "Settled in batch REC-2026-1212-01",
      },
    ],
    history: [{ label: "Captured via Razorpay", time: "Dec 12, 2026 · 08:45:12 IST", tone: "success" }],
  },
  {
    id: "payu_9948207120",
    ref: "ORD-2026-89704",
    amount: 9240.0,
    currency: "INR",
    status: "Pending",
    gateway: "PayU",
    createdAt: "Dec 10, 2026 · 17:50 IST",
    dateGroup: "30d",
    method: "UPI · Collect",
    mihpayid: "403993715532015120",
    customer: "vendor@malabartech.in",
    attempts: [
      {
        title: "Attempt #1 · PayU UPI",
        time: "17:50:19 IST",
        result: "Pending",
        tone: "warning",
        detail: "Awaiting VPA approval",
      },
    ],
    history: [{ label: "Pending customer approval", time: "Dec 10, 2026 · 17:50:20 IST", tone: "warning" }],
  },
];

function formatAmount(num, currency) {
  const value = Number(num || 0);
  if (currency === "USD") {
    return "$" + value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  return "₹" + value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function mapApiPaymentStatus(status) {
  const s = (status || "").toUpperCase();
  if (s === "SUCCESS") return "Captured";
  if (s === "FAILED") return "Failed";
  if (s === "REFUNDED" || s === "PARTIALLY_REFUNDED") return "Refunded";
  return "Pending";
}

function formatIsoTimestamp(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return (
    d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) +
    " · " +
    d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false }) +
    " IST"
  );
}

function StatusChip({ status }) {
  if (status === "Captured") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-success-tint text-success text-[11px] font-medium whitespace-nowrap">
        <span className="w-1.5 h-1.5 rounded-full bg-success" />
        Captured
      </span>
    );
  }
  if (status === "Pending") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-warning-tint text-warning text-[11px] font-medium whitespace-nowrap">
        <span className="w-1.5 h-1.5 rounded-full bg-warning" />
        Pending
      </span>
    );
  }
  if (status === "Failed") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-danger-tint text-danger text-[11px] font-medium whitespace-nowrap">
        <span className="w-1.5 h-1.5 rounded-full bg-danger" />
        Failed
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-neutral-tint text-neutral-ink text-[11px] font-medium whitespace-nowrap">
      <span className="w-1.5 h-1.5 rounded-full bg-neutral-ink" />
      Refunded
    </span>
  );
}

export default function PaymentsPage({ onOpenMenu }) {
  const [connected, setConnected] = useState(false);
  const [livePayments, setLivePayments] = useState([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [dateFilter, setDateFilter] = useState("30d");
  const [gatewayFilter, setGatewayFilter] = useState("all");

  const [selectedPayment, setSelectedPayment] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const [formRef, setFormRef] = useState("ORD-2026-90425");
  const [formAmount, setFormAmount] = useState("14500.00");
  const [formCurrency, setFormCurrency] = useState("INR");
  const [formMethod, setFormMethod] = useState("UPI · Collect");
  const [formEmail, setFormEmail] = useState("finance-test@acmeretail.in");

  const loadPayments = useCallback(async () => {
    const res = await fetchPaymentsPageData();
    setConnected(res.connected);
    if (res.connected && Array.isArray(res.payments)) {
      const txnsByPayment = {};
      for (const t of res.gatewayTransactions || []) {
        if (!t.payment_id) continue;
        if (!txnsByPayment[t.payment_id]) txnsByPayment[t.payment_id] = [];
        txnsByPayment[t.payment_id].push(t);
      }

      const mapped = res.payments.map((p) => {
        const txns = txnsByPayment[p.id] || [];
        const mappedStatus = mapApiPaymentStatus(p.status);
        const createdDate = p.created_at ? new Date(p.created_at) : null;
        const ageDays = createdDate
          ? (Date.now() - createdDate.getTime()) / (1000 * 60 * 60 * 24)
          : 30;
        return {
          id: p.id,
          shortId: `pay_${String(p.id).slice(0, 8)}`,
          ref: p.merchant_reference,
          amount: Number(p.amount),
          currency: p.currency || "INR",
          status: mappedStatus,
          gateway: "PayU",
          createdAt: formatIsoTimestamp(p.created_at),
          dateGroup: ageDays <= 1 ? "today" : ageDays <= 7 ? "7d" : "30d",
          method: "PayU · Test Mode",
          mihpayid: txns[0]?.payu_transaction_id || "Pending callback",
          customer: "ops@acmeretail.in",
          attempts:
            txns.length > 0
              ? txns.map((t, i) => ({
                  title: `Attempt #${i + 1} · ${t.merchant_transaction_id}`,
                  time: formatIsoTimestamp(t.transaction_time),
                  result: mapApiPaymentStatus(t.status),
                  tone:
                    t.status === "SUCCESS"
                      ? "success"
                      : t.status === "FAILED"
                      ? "danger"
                      : "warning",
                  detail: `Amount ${formatAmount(t.amount, t.currency)} · ${t.payu_transaction_id || "No PayU ref"}`,
                }))
              : [
                  {
                    title: "Payment record created",
                    time: formatIsoTimestamp(p.created_at),
                    result: mappedStatus,
                    tone: mappedStatus === "Captured" ? "success" : "warning",
                    detail: "No gateway attempt recorded yet",
                  },
                ],
          history: [
            {
              label: `Status: ${mappedStatus}`,
              time: formatIsoTimestamp(p.updated_at || p.created_at),
              tone:
                mappedStatus === "Captured"
                  ? "success"
                  : mappedStatus === "Failed"
                  ? "danger"
                  : "warning",
            },
            {
              label: "Payment initiated",
              time: formatIsoTimestamp(p.created_at),
              tone: "neutral",
            },
          ],
        };
      });
      setLivePayments(mapped);
    }
  }, []);

  useEffect(() => {
    loadPayments();
  }, [loadPayments]);

  const paymentsList = connected ? livePayments : DEMO_PAYMENTS;

  const summary = useMemo(() => {
    if (!connected) {
      return {
        total: 10248,
        volumeText: "₹4,82,19,400 demo volume",
        captured: 9611,
        capturedPct: "93.8%",
        pending: 336,
        pendingPct: "3.3%",
        failed: 301,
        failedPct: "2.9%",
      };
    }
    const total = paymentsList.length;
    const captured = paymentsList.filter((p) => p.status === "Captured").length;
    const pending = paymentsList.filter((p) => p.status === "Pending").length;
    const failed = paymentsList.filter((p) => p.status === "Failed").length;
    const volume = paymentsList.reduce((acc, p) => acc + (p.amount || 0), 0);
    const pct = (n) => (total > 0 ? ((n / total) * 100).toFixed(1) + "%" : "0.0%");
    return {
      total,
      volumeText: `${formatAmount(volume, "INR")} live volume`,
      captured,
      capturedPct: pct(captured),
      pending,
      pendingPct: pct(pending),
      failed,
      failedPct: pct(failed),
    };
  }, [connected, paymentsList]);

  const filteredPayments = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return paymentsList.filter((p) => {
      const matchQ =
        !q ||
        String(p.id).toLowerCase().includes(q) ||
        String(p.shortId || "").toLowerCase().includes(q) ||
        String(p.ref).toLowerCase().includes(q);
      const matchSt = statusFilter === "all" || p.status === statusFilter;
      const matchGw = gatewayFilter === "all" || p.gateway === gatewayFilter;
      const matchDt =
        dateFilter === "30d" ||
        (dateFilter === "7d" && (p.dateGroup === "7d" || p.dateGroup === "today")) ||
        (dateFilter === "today" && p.dateGroup === "today");
      return matchQ && matchSt && matchGw && matchDt;
    });
  }, [paymentsList, searchQuery, statusFilter, gatewayFilter, dateFilter]);

  const handleCreatePayment = async (e) => {
    e.preventDefault();
    setFormError("");
    setSubmitting(true);
    try {
      const created = await createPayment({
        merchant_reference: formRef.trim(),
        amount: Number(formAmount),
        currency: formCurrency,
        status: "PENDING",
      });
      await loadPayments();
      setModalOpen(false);
      setSelectedPayment({
        id: created.id,
        shortId: `pay_${String(created.id).slice(0, 8)}`,
        ref: created.merchant_reference,
        amount: Number(created.amount),
        currency: created.currency,
        status: mapApiPaymentStatus(created.status),
        gateway: "PayU",
        createdAt: formatIsoTimestamp(created.created_at),
        method: formMethod,
        mihpayid: "Pending callback",
        customer: formEmail,
        attempts: [
          {
            title: "Attempt #1 · PayU Test Mode",
            time: formatIsoTimestamp(created.created_at),
            result: "Initiated",
            tone: "warning",
            detail: "Created via SettleIQ API",
          },
        ],
        history: [
          {
            label: "Payment initiated via PayU Test Mode",
            time: formatIsoTimestamp(created.created_at),
            tone: "warning",
          },
        ],
      });
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create payment.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="p-5 sm:p-6 lg:p-8 flex flex-col gap-6 max-w-[1440px] w-full mx-auto">
      {/* Header */}
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onOpenMenu}
            aria-label="Open navigation"
            className="lg:hidden inline-flex items-center justify-center w-9 h-9 rounded-lg border border-border bg-surface text-ink"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              menu
            </span>
          </button>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="font-serif text-[30px] leading-tight tracking-tight text-ink font-normal">
                Payments
              </h1>
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-warning-tint text-warning font-mono text-[11px] font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-warning" />
                PayU · Test Mode
              </span>
            </div>
            <p className="mt-1 text-[12px] text-ink-muted">
              Manage and monitor incoming payment transactions.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 whitespace-nowrap transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              add
            </span>
            <span>Initiate payment</span>
          </button>

          <button
            type="button"
            onClick={loadPayments}
            aria-label="Notifications"
            className="relative inline-flex items-center justify-center w-9 h-9 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink hover:border-border-strong transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              notifications
            </span>
            <span className="absolute top-2 right-2 w-1.5 h-1.5 rounded-full bg-danger" />
          </button>

          <button
            type="button"
            aria-label="Account profile"
            className="w-9 h-9 rounded-lg border border-border bg-ink text-[12px] font-semibold text-white flex items-center justify-center hover:bg-ink/90 transition-colors"
          >
            RS
          </button>
        </div>
      </header>

      {/* Summary Cards: ONE white card split into 4 cells with dividers */}
      <section
        aria-label="Payment summary metrics"
        className="bg-surface border border-border rounded-card grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border"
      >
        <div className="p-6 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Total Payments</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {summary.total.toLocaleString("en-IN")}
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium tabular-nums">
              +4.2%
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono tabular-nums">
            {summary.volumeText}
          </span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Successful Payments</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {summary.captured.toLocaleString("en-IN")}
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium tabular-nums">
              {summary.capturedPct}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono tabular-nums">
            +0.6 pt capture rate
          </span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2 sm:border-t xl:border-t-0 border-border">
          <span className="text-[12px] font-medium text-ink-muted">Pending Payments</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {summary.pending.toLocaleString("en-IN")}
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-warning-tint text-warning font-mono text-[11px] font-medium tabular-nums">
              {summary.pendingPct}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono tabular-nums">
            Awaiting gateway callback
          </span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2 sm:border-t xl:border-t-0 border-border">
          <span className="text-[12px] font-medium text-ink-muted">Failed Payments</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {summary.failed.toLocaleString("en-IN")}
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-danger-tint text-danger font-mono text-[11px] font-medium tabular-nums">
              {summary.failedPct}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono tabular-nums">
            18 retried in last 24h
          </span>
        </div>
      </section>

      {/* Transactions Table Card */}
      <section
        aria-label="Payment transactions"
        className="bg-surface border border-border rounded-card overflow-hidden flex flex-col"
      >
        <div className="px-5 py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
          <div className="relative flex-1 min-w-[240px] max-w-md">
            <span
              className="material-symbols-outlined text-[16px] text-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            >
              search
            </span>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by payment ID or merchant reference…"
              aria-label="Search by payment ID or merchant reference"
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-border bg-paper/50 text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:ring-0 focus:bg-surface focus:outline-none transition-colors"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter by payment status"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:ring-0 focus:outline-none"
            >
              <option value="all">Status: All</option>
              <option value="Captured">Captured</option>
              <option value="Pending">Pending</option>
              <option value="Failed">Failed</option>
              <option value="Refunded">Refunded</option>
            </select>

            <select
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              aria-label="Filter by date range"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:ring-0 focus:outline-none"
            >
              <option value="30d">Nov 21 – Dec 20</option>
              <option value="7d">Last 7 days</option>
              <option value="today">Today (Dec 20)</option>
            </select>

            <select
              value={gatewayFilter}
              onChange={(e) => setGatewayFilter(e.target.value)}
              aria-label="Filter by gateway"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:ring-0 focus:outline-none"
            >
              <option value="all">Gateway: All</option>
              <option value="PayU">PayU (Test Mode)</option>
              <option value="Razorpay">Razorpay</option>
            </select>
          </div>
        </div>

        <div className="w-full overflow-x-auto bg-surface">
          <table className="w-full min-w-[920px] text-left border-collapse bg-surface">
            <thead className="bg-surface">
              <tr className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                <th className="px-5 py-3 bg-surface">Payment ID</th>
                <th className="px-3 py-3 bg-surface">Merchant Reference</th>
                <th className="px-3 py-3 text-right bg-surface">Amount</th>
                <th className="px-3 py-3 bg-surface">Currency</th>
                <th className="px-3 py-3 bg-surface">Payment Status</th>
                <th className="px-3 py-3 bg-surface">Gateway</th>
                <th className="px-3 py-3 bg-surface">Created At</th>
                <th className="px-5 py-3 text-right bg-surface">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border text-[13px] bg-surface">
              {filteredPayments.map((p) => (
                <tr
                  key={p.id}
                  onClick={() => setSelectedPayment(p)}
                  className="h-11 hover:bg-surface-subtle transition-colors cursor-pointer"
                >
                  <td className="px-5 font-mono text-[12px] font-medium text-ink whitespace-nowrap">
                    {p.shortId || p.id}
                  </td>
                  <td className="px-3 font-mono text-[12px] text-ink-muted whitespace-nowrap">
                    {p.ref}
                  </td>
                  <td className="px-3 text-right font-mono text-[12px] text-ink tabular-nums whitespace-nowrap">
                    {formatAmount(p.amount, p.currency)}
                  </td>
                  <td className="px-3 font-mono text-[12px] text-ink-muted whitespace-nowrap">
                    {p.currency}
                  </td>
                  <td className="px-3 whitespace-nowrap">
                    <StatusChip status={p.status} />
                  </td>
                  <td className="px-3 text-ink whitespace-nowrap">
                    {p.gateway}
                    {p.gateway === "PayU" && (
                      <span className="text-[11px] text-ink-muted"> (Test)</span>
                    )}
                  </td>
                  <td className="px-3 font-mono text-[12px] text-ink-muted tabular-nums whitespace-nowrap">
                    {p.createdAt}
                  </td>
                  <td className="px-5 text-right whitespace-nowrap">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedPayment(p);
                      }}
                      className="text-[12px] font-medium text-teal-accent hover:underline cursor-pointer"
                    >
                      View details
                    </button>
                  </td>
                </tr>
              ))}
              {filteredPayments.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-5 py-8 text-center text-ink-muted">
                    No payments match the current filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <footer className="px-5 py-3 bg-surface-subtle border-t border-border flex flex-wrap items-center justify-between gap-3 text-[12px] text-ink-muted">
          <span className="font-mono tabular-nums">
            Showing {filteredPayments.length} of{" "}
            {connected ? paymentsList.length : "10,248 illustrative demo"} records
          </span>
          <span className="font-mono text-[11px]">
            {connected ? "Environment: Live SettleIQ API" : "Environment: PayU Sandbox · Demo Data"}
          </span>
        </footer>
      </section>

      {/* Slide-Over Payment Details Drawer */}
      {selectedPayment && (
        <>
          <div
            className="fixed inset-0 bg-ink/30 z-40"
            onClick={() => setSelectedPayment(null)}
          />
          <aside
            aria-label="Payment details"
            className="fixed inset-y-0 right-0 z-50 w-full max-w-[480px] bg-surface border-l border-border flex flex-col justify-between"
          >
            <div className="flex-1 overflow-y-auto">
              <header className="px-6 py-5 border-b border-border flex items-start justify-between gap-4 sticky top-0 bg-surface z-10">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[14px] font-semibold text-ink">
                      {selectedPayment.shortId || selectedPayment.id}
                    </span>
                    <StatusChip status={selectedPayment.status} />
                  </div>
                  <p className="mt-1 font-mono text-[12px] text-ink-muted">
                    {selectedPayment.ref} · {selectedPayment.gateway} Test Mode
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedPayment(null)}
                  aria-label="Close payment details"
                  className="p-1.5 rounded-lg border border-border text-ink-muted hover:text-ink hover:bg-paper cursor-pointer"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </header>

              <div className="p-6 flex flex-col gap-6">
                <div className="p-4 rounded-card bg-paper border border-border flex items-center justify-between">
                  <div>
                    <span className="block text-[11px] uppercase tracking-wider text-ink-muted font-medium">
                      Transaction Amount
                    </span>
                    <span className="font-serif text-[34px] leading-none text-ink tabular-nums mt-1 block">
                      {formatAmount(selectedPayment.amount, selectedPayment.currency)}
                    </span>
                  </div>
                  <div className="text-right">
                    <span className="block text-[11px] uppercase tracking-wider text-ink-muted font-medium">
                      Method
                    </span>
                    <span className="font-mono text-[12px] text-ink mt-1 block">
                      {selectedPayment.method}
                    </span>
                  </div>
                </div>

                <section>
                  <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-3">
                    Payment Information
                  </h3>
                  <dl className="divide-y divide-border border border-border rounded-card text-[12px]">
                    <div className="px-4 py-2.5 flex items-center justify-between gap-4">
                      <dt className="text-ink-muted">Payment ID</dt>
                      <dd className="font-mono text-ink truncate max-w-[240px]">
                        {selectedPayment.id}
                      </dd>
                    </div>
                    <div className="px-4 py-2.5 flex items-center justify-between gap-4">
                      <dt className="text-ink-muted">Merchant Reference</dt>
                      <dd className="font-mono text-ink">{selectedPayment.ref}</dd>
                    </div>
                    <div className="px-4 py-2.5 flex items-center justify-between gap-4">
                      <dt className="text-ink-muted">Gateway</dt>
                      <dd className="text-ink font-medium">{selectedPayment.gateway} · Test Mode</dd>
                    </div>
                    <div className="px-4 py-2.5 flex items-center justify-between gap-4">
                      <dt className="text-ink-muted">PayU mihpayid</dt>
                      <dd className="font-mono text-ink">{selectedPayment.mihpayid}</dd>
                    </div>
                    <div className="px-4 py-2.5 flex items-center justify-between gap-4">
                      <dt className="text-ink-muted">Customer</dt>
                      <dd className="font-mono text-ink">{selectedPayment.customer}</dd>
                    </div>
                  </dl>
                </section>

                <section>
                  <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-3">
                    Gateway Transaction Attempts
                  </h3>
                  <div className="flex flex-col gap-2.5">
                    {selectedPayment.attempts.map((a, idx) => {
                      const badgeClass =
                        a.tone === "success"
                          ? "bg-success-tint text-success"
                          : a.tone === "danger"
                          ? "bg-danger-tint text-danger"
                          : a.tone === "warning"
                          ? "bg-warning-tint text-warning"
                          : "bg-neutral-tint text-neutral-ink";
                      return (
                        <div key={idx} className="p-3 rounded-lg border border-border bg-surface-subtle">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[12px] font-medium text-ink">{a.title}</span>
                            <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${badgeClass}`}>
                              {a.result}
                            </span>
                          </div>
                          <div className="mt-1 flex items-center justify-between text-[11px] text-ink-muted font-mono gap-2">
                            <span className="truncate">{a.detail}</span>
                            <span className="shrink-0">{a.time}</span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </section>

                <section>
                  <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-3">
                    Status History &amp; Timestamps
                  </h3>
                  <ol className="relative border-l border-border ml-2 pl-4 flex flex-col gap-4 text-[12px]">
                    {selectedPayment.history.map((h, idx) => {
                      const dotColor =
                        h.tone === "success"
                          ? "bg-success"
                          : h.tone === "danger"
                          ? "bg-danger"
                          : h.tone === "warning"
                          ? "bg-warning"
                          : h.tone === "teal"
                          ? "bg-teal-accent"
                          : "bg-neutral-ink";
                      return (
                        <li key={idx} className="relative">
                          <span className={`absolute -left-[21px] top-1.5 w-2 h-2 rounded-full ${dotColor}`} />
                          <span className="block font-medium text-ink">{h.label}</span>
                          <span className="block font-mono text-[11px] text-ink-muted mt-0.5">
                            {h.time}
                          </span>
                        </li>
                      );
                    })}
                  </ol>
                </section>
              </div>
            </div>

            <footer className="px-6 py-4 border-t border-border bg-surface-subtle flex items-center justify-between gap-3">
              <span className="font-mono text-[11px] text-ink-muted">
                {connected ? "Live SettleIQ record" : "Demo inspection view"}
              </span>
              <button
                type="button"
                onClick={() => setSelectedPayment(null)}
                className="px-3.5 py-2 rounded-lg border border-border bg-surface text-[13px] font-medium text-ink hover:bg-paper cursor-pointer"
              >
                Close
              </button>
            </footer>
          </aside>
        </>
      )}

      {/* Initiate Payment Modal */}
      {modalOpen && (
        <>
          <div className="fixed inset-0 bg-ink/40 z-40" onClick={() => setModalOpen(false)} />
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="modal-title"
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
          >
            <div className="w-full max-w-[460px] bg-surface border border-border rounded-card overflow-hidden">
              <header className="px-6 py-4 border-b border-border flex items-center justify-between">
                <div>
                  <h2 id="modal-title" className="text-[15px] font-semibold text-ink">
                    Initiate Payment
                  </h2>
                  <p className="text-[12px] text-ink-muted mt-0.5">
                    Create a simulated payment via PayU · Test Mode
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  aria-label="Close modal"
                  className="p-1.5 rounded-lg border border-border text-ink-muted hover:text-ink hover:bg-paper cursor-pointer"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </header>

              <form onSubmit={handleCreatePayment} className="p-6 flex flex-col gap-4">
                {formError && (
                  <div className="px-3 py-2 rounded-lg bg-danger-tint text-danger text-[12px]">
                    {formError}
                  </div>
                )}

                <div>
                  <label htmlFor="form-ref" className="block text-[12px] font-medium text-ink mb-1">
                    Merchant Reference
                  </label>
                  <input
                    id="form-ref"
                    type="text"
                    value={formRef}
                    onChange={(e) => setFormRef(e.target.value)}
                    required
                    className="w-full px-3 py-2 rounded-lg border border-border bg-surface font-mono text-[13px] text-ink focus:border-ink focus:outline-none"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="form-amount" className="block text-[12px] font-medium text-ink mb-1">
                      Amount
                    </label>
                    <input
                      id="form-amount"
                      type="number"
                      step="0.01"
                      min="1"
                      value={formAmount}
                      onChange={(e) => setFormAmount(e.target.value)}
                      required
                      className="w-full px-3 py-2 rounded-lg border border-border bg-surface font-mono text-[13px] text-ink focus:border-ink focus:outline-none"
                    />
                  </div>
                  <div>
                    <label htmlFor="form-currency" className="block text-[12px] font-medium text-ink mb-1">
                      Currency
                    </label>
                    <select
                      id="form-currency"
                      value={formCurrency}
                      onChange={(e) => setFormCurrency(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-border bg-surface font-mono text-[13px] text-ink focus:border-ink focus:outline-none"
                    >
                      <option value="INR">INR (₹)</option>
                      <option value="USD">USD ($)</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="form-gateway" className="block text-[12px] font-medium text-ink mb-1">
                      Gateway
                    </label>
                    <input
                      id="form-gateway"
                      type="text"
                      value="PayU · Test Mode"
                      readOnly
                      className="w-full px-3 py-2 rounded-lg border border-border bg-paper text-[13px] text-ink-muted cursor-not-allowed"
                    />
                  </div>
                  <div>
                    <label htmlFor="form-method" className="block text-[12px] font-medium text-ink mb-1">
                      Payment Method
                    </label>
                    <select
                      id="form-method"
                      value={formMethod}
                      onChange={(e) => setFormMethod(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
                    >
                      <option value="UPI · Collect">UPI</option>
                      <option value="Card · Visa">Credit / Debit Card</option>
                      <option value="NetBanking · HDFC">NetBanking</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label htmlFor="form-email" className="block text-[12px] font-medium text-ink mb-1">
                    Customer Email
                  </label>
                  <input
                    id="form-email"
                    type="email"
                    value={formEmail}
                    onChange={(e) => setFormEmail(e.target.value)}
                    required
                    className="w-full px-3 py-2 rounded-lg border border-border bg-surface font-mono text-[13px] text-ink focus:border-ink focus:outline-none"
                  />
                </div>

                <div className="pt-2 flex items-center justify-end gap-2 border-t border-border">
                  <button
                    type="button"
                    onClick={() => setModalOpen(false)}
                    className="px-3.5 py-2 rounded-lg border border-border bg-surface text-[13px] font-medium text-ink hover:bg-paper cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 disabled:opacity-60 cursor-pointer"
                  >
                    {submitting ? "Creating..." : "Create test payment"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
