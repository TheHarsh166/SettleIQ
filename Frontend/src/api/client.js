const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) {
        detail = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new Error(detail);
  }

  return response.json();
}

export async function fetchOverviewDashboardData() {
  const [overviewRes, paymentsRes, exceptionsRes, investigationsRes, runsRes] =
    await Promise.allSettled([
      requestJson("/analytics/overview"),
      requestJson("/payments?limit=100"),
      requestJson("/exceptions?limit=6"),
      requestJson("/investigations?limit=3"),
      requestJson("/reconciliation/runs?limit=10"),
    ]);

  const anySucceeded = [
    overviewRes,
    paymentsRes,
    exceptionsRes,
    investigationsRes,
    runsRes,
  ].some((r) => r.status === "fulfilled");

  return {
    connected: anySucceeded,
    overview: overviewRes.status === "fulfilled" ? overviewRes.value : null,
    payments: paymentsRes.status === "fulfilled" ? paymentsRes.value : null,
    exceptions: exceptionsRes.status === "fulfilled" ? exceptionsRes.value : null,
    investigations: investigationsRes.status === "fulfilled" ? investigationsRes.value : null,
    runs: runsRes.status === "fulfilled" ? runsRes.value : null,
  };
}

export async function fetchPaymentsPageData() {
  const [paymentsRes, txnsRes] = await Promise.allSettled([
    requestJson("/payments?limit=100"),
    requestJson("/gateway-transactions?limit=100"),
  ]);

  return {
    connected: paymentsRes.status === "fulfilled",
    payments: paymentsRes.status === "fulfilled" ? paymentsRes.value : null,
    gatewayTransactions: txnsRes.status === "fulfilled" ? txnsRes.value : [],
  };
}

export async function createPayment(payload) {
  return requestJson("/payments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function triggerReconciliationRun() {
  return requestJson("/reconciliation/runs", { method: "POST" });
}

export async function fetchReconciliationPageData(selectedRunId = null) {
  const [overviewRes, runsRes, paymentsRes, txnsRes] = await Promise.allSettled([
    requestJson("/analytics/overview"),
    requestJson("/reconciliation/runs?limit=10"),
    requestJson("/payments?limit=100"),
    requestJson("/gateway-transactions?limit=100"),
  ]);

  const runs = runsRes.status === "fulfilled" && Array.isArray(runsRes.value) ? runsRes.value : [];
  const targetRunId = selectedRunId || runs[0]?.id || null;

  let results = [];
  if (targetRunId) {
    try {
      results = await requestJson(`/reconciliation/runs/${targetRunId}/results?limit=100`);
    } catch {
      results = [];
    }
  }

  return {
    connected: overviewRes.status === "fulfilled" || runsRes.status === "fulfilled",
    overview: overviewRes.status === "fulfilled" ? overviewRes.value : null,
    runs,
    results: Array.isArray(results) ? results : [],
    payments: paymentsRes.status === "fulfilled" ? paymentsRes.value : [],
    gatewayTransactions: txnsRes.status === "fulfilled" ? txnsRes.value : [],
  };
}

export async function fetchExceptionsPageData() {
  const [overviewRes, exceptionsRes] = await Promise.allSettled([
    requestJson("/analytics/overview"),
    requestJson("/exceptions?limit=100"),
  ]);

  return {
    connected: overviewRes.status === "fulfilled" || exceptionsRes.status === "fulfilled",
    overview: overviewRes.status === "fulfilled" ? overviewRes.value : null,
    exceptions:
      exceptionsRes.status === "fulfilled" && Array.isArray(exceptionsRes.value)
        ? exceptionsRes.value
        : [],
  };
}

export async function fetchExceptionDetails(exceptionId) {
  const [historyRes, occurrencesRes] = await Promise.allSettled([
    requestJson(`/exceptions/${exceptionId}/history`),
    requestJson(`/exceptions/${exceptionId}/occurrences`),
  ]);

  return {
    history:
      historyRes.status === "fulfilled" && Array.isArray(historyRes.value)
        ? historyRes.value
        : [],
    occurrences:
      occurrencesRes.status === "fulfilled" && Array.isArray(occurrencesRes.value)
        ? occurrencesRes.value
        : [],
  };
}

export async function updateExceptionStatus(exceptionId, payload) {
  return requestJson(`/exceptions/${exceptionId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function startExceptionInvestigation(exceptionId) {
  return requestJson("/investigations", {
    method: "POST",
    body: JSON.stringify({ exception_id: exceptionId }),
  });
}

export async function fetchPolicies() {
  return requestJson("/policies?limit=100");
}

export async function uploadPolicyPdf(file, documentType = "GENERAL") {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("document_type", documentType);

  const response = await fetch(`${API_BASE}/policies/upload`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    let detail = `Upload failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) {
        detail = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new Error(detail);
  }
  return response.json();
}

export async function deletePolicy(policyId) {
  return requestJson(`/policies/${policyId}`, { method: "DELETE" });
}

export async function askPolicyQuestion(question, topK = 5) {
  return requestJson("/policies/ask", {
    method: "POST",
    body: JSON.stringify({ question, top_k: topK }),
  });
}

export async function fetchInvestigationsPageData() {
  const [invRes, excRes] = await Promise.allSettled([
    requestJson("/investigations?limit=100"),
    requestJson("/exceptions?limit=100"),
  ]);

  return {
    connected: invRes.status === "fulfilled",
    investigations: invRes.status === "fulfilled" ? invRes.value?.items || [] : [],
    total: invRes.status === "fulfilled" ? invRes.value?.total || 0 : 0,
    exceptions:
      excRes.status === "fulfilled" && Array.isArray(excRes.value) ? excRes.value : [],
  };
}

export async function triggerInvestigation(exceptionId, investigationQuestion = "") {
  const body = { exception_id: exceptionId };
  if (investigationQuestion && investigationQuestion.trim()) {
    body.investigation_question = investigationQuestion.trim();
  }
  return requestJson("/investigations", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function submitInvestigationReview(
  investigationId,
  reviewStatus,
  reviewerId,
  reviewNotes
) {
  return requestJson(`/investigations/${investigationId}/review`, {
    method: "PATCH",
    headers: {
      "X-Operator-Id": reviewerId || "ops-reviewer",
    },
    body: JSON.stringify({
      review_status: reviewStatus,
      reviewer_id: reviewerId || "ops-reviewer",
      review_notes: reviewNotes,
    }),
  });
}

export async function fetchAnalyticsPageData() {
  const [overviewRes, runsRes, invRes, payRes, txnRes] = await Promise.allSettled([
    requestJson("/analytics/overview"),
    requestJson("/reconciliation/runs?limit=20"),
    requestJson("/investigations?limit=100"),
    requestJson("/payments?limit=100"),
    requestJson("/gateway-transactions?limit=100"),
  ]);

  return {
    connected: overviewRes.status === "fulfilled" || invRes.status === "fulfilled",
    overview: overviewRes.status === "fulfilled" ? overviewRes.value : null,
    runs: runsRes.status === "fulfilled" && Array.isArray(runsRes.value) ? runsRes.value : [],
    investigations: invRes.status === "fulfilled" ? invRes.value?.items || [] : [],
    payments: payRes.status === "fulfilled" && Array.isArray(payRes.value) ? payRes.value : [],
    gatewayTransactions:
      txnRes.status === "fulfilled" && Array.isArray(txnRes.value) ? txnRes.value : [],
  };
}

export async function fetchSystemHealth() {
  const healthBase = API_BASE.replace(/\/api\/v1\/?$/, "");
  const [appRes, dbRes] = await Promise.allSettled([
    fetch(`${healthBase}/health`).then((r) => (r.ok ? r.json() : Promise.reject(r.status))),
    fetch(`${healthBase}/health/db`).then((r) => (r.ok ? r.json() : Promise.reject(r.status))),
  ]);

  return {
    apiHealthy: appRes.status === "fulfilled",
    dbHealthy: dbRes.status === "fulfilled",
    apiStatus: appRes.status === "fulfilled" ? appRes.value?.status : "unreachable",
    dbStatus: dbRes.status === "fulfilled" ? dbRes.value?.database : "disconnected",
  };
}

export async function fetchGlobalShellData() {
  const [overviewRes, invRes, excRes] = await Promise.allSettled([
    requestJson("/analytics/overview"),
    requestJson("/investigations?limit=5"),
    requestJson("/exceptions?limit=5"),
  ]);

  const openExceptions =
    overviewRes.status === "fulfilled"
      ? (overviewRes.value?.exceptions?.open_exceptions || 0) +
        (overviewRes.value?.exceptions?.investigating_exceptions || 0)
      : null;

  const invItems = invRes.status === "fulfilled" ? invRes.value?.items || [] : [];
  const activeInvestigations =
    invRes.status === "fulfilled"
      ? invItems.filter((i) => i.status === "RUNNING" || i.review_status === "PENDING").length
      : null;

  const recentExceptions =
    excRes.status === "fulfilled" && Array.isArray(excRes.value) ? excRes.value : [];

  return {
    connected: overviewRes.status === "fulfilled" || invRes.status === "fulfilled",
    openExceptions,
    activeInvestigations,
    recentExceptions,
    pendingReviews: invItems.filter(
      (i) => i.status === "COMPLETED" && i.review_status === "PENDING"
    ),
  };
}
