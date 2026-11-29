import type {
  AdjudicateRequest,
  AdjudicateResponse,
  AdjudicationsResponse,
  AppScamSimRequest,
  AppScamSimResponse,
  EvalReport,
  KyaSimRequest,
  KyaSimResponse,
  PoisonSimRequest,
  PoisonSimResponse,
  PromoteResponse,
  ReplayCampaignResponse,
  ReportSource,
  SarArtifactResponse,
  SelfLearningDashboard,
  StatusResponse,
} from "../types/domain";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  const payload = (await res.json()) as T & { error?: string };
  if (!res.ok) {
    throw new Error(payload?.error || `HTTP ${res.status} on ${url}`);
  }
  return payload;
}

export const api = {
  getStatus: (signal?: AbortSignal) =>
    requestJson<StatusResponse>("/api/status", { method: "GET", signal }),

  getEvalReport: (source: ReportSource, signal?: AbortSignal) =>
    requestJson<EvalReport>(`/api/eval-report?source=${encodeURIComponent(source)}`, {
      method: "GET",
      signal,
    }),

  getSelfLearning: (refresh = false, signal?: AbortSignal) =>
    requestJson<SelfLearningDashboard>(`/api/selflearning?refresh=${refresh ? "1" : "0"}`, {
      method: "GET",
      signal,
    }),

  getArtifact: (hash: string) =>
    requestJson<SarArtifactResponse>(`/api/artifact/${encodeURIComponent(hash)}`, {
      method: "GET",
    }),

  replayCampaignLive: (campaignId: string) =>
    requestJson<ReplayCampaignResponse>("/api/replay/campaign", {
      method: "POST",
      body: JSON.stringify({ campaign_id: campaignId, live: true }),
    }),

  promoteTtp: (campaignId: string) =>
    requestJson<PromoteResponse>("/api/promote", {
      method: "POST",
      body: JSON.stringify({
        campaign_id: campaignId,
        summary_text: `Confirmed TTP from ${campaignId}: cross-channel ATO pattern verified with negative AAL2 travel constraint.`,
        live: true,
      }),
    }),

  verifySelfLearningGap: (logId: string, query: string) =>
    requestJson<{ live: boolean; verify_result?: unknown }>("/api/selflearning/verify", {
      method: "POST",
      body: JSON.stringify({
        log_id: logId,
        gap_summary: `Playbook remediation rule for query '${query}': include verified ASN, device fingerprint, cross-agent history, and travel-exemption provenance checks.`,
      }),
    }),

  boostSelfLearning: (maxVerifies = 4) =>
    requestJson<{ live: boolean; calibration_searches: number; remediated_count: number }>(
      "/api/selflearning/boost",
      {
        method: "POST",
        body: JSON.stringify({ max_verifies: maxVerifies }),
      }
    ),

  simulatePoison: (body: PoisonSimRequest) =>
    requestJson<PoisonSimResponse>("/api/redteam/poison", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  simulateAppScam: (body: AppScamSimRequest) =>
    requestJson<AppScamSimResponse>("/api/redteam/app-scam", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  simulateKya: (body: KyaSimRequest) =>
    requestJson<KyaSimResponse>("/api/redteam/kya", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  getAdjudications: (signal?: AbortSignal) =>
    requestJson<AdjudicationsResponse>("/api/adjudications", {
      method: "GET",
      signal,
    }),

  adjudicateEvent: (body: AdjudicateRequest) =>
    requestJson<AdjudicateResponse>("/api/adjudicate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};
