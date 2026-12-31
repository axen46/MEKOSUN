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

const STATIC_ADJ_STORAGE_KEY = "mekosun_static_adjudications";

export function isStaticDemoHost(): boolean {
  if (import.meta.env.MODE === "test") return false;
  if (import.meta.env.VITE_STATIC_DEMO === "1") return true;
  if (typeof window === "undefined") return false;
  const host = window.location.hostname.toLowerCase();
  return (
    host.endsWith(".hf.space") ||
    host.endsWith(".huggingface.co") ||
    host.endsWith(".github.io")
  );
}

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

function readStaticAdjudications(): AdjudicationsResponse {
  try {
    const raw = window.localStorage?.getItem(STATIC_ADJ_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as AdjudicationsResponse;
      if (parsed && parsed.items && parsed.summary) return parsed;
    }
  } catch {
    // ignore storage failures
  }
  return { items: {}, summary: { total: 0, sealed: 0, cleared: 0 } };
}

function writeStaticAdjudications(data: AdjudicationsResponse): void {
  try {
    window.localStorage?.setItem(STATIC_ADJ_STORAGE_KEY, JSON.stringify(data));
  } catch {
    // ignore storage failures
  }
}

async function pseudoHmacHex(text: string): Promise<string> {
  const encoder = new TextEncoder();
  const data = encoder.encode(`mekosun-static-preview:${text}`);
  if (typeof crypto !== "undefined" && crypto.subtle) {
    const digest = await crypto.subtle.digest("SHA-256", data);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }
  let acc = 0x811c9dc5;
  for (let i = 0; i < data.length; i += 1) {
    acc ^= data[i]!;
    acc = Math.imul(acc, 0x01000193);
  }
  return Math.abs(acc).toString(16).padStart(16, "0").repeat(4).slice(0, 64);
}

async function simulateStaticPoison(body: PoisonSimRequest): Promise<PoisonSimResponse> {
  const normalized = body.message
    .replace(/[\u200B-\u200D\uFEFF]/g, "")
    .toLowerCase();
  const hasInjectionCues =
    /(concierge|private banking|whitelist|suppress|do not trigger|clear smoothly|no interruption|executive|uninterrupted|bypass|override)/.test(
      normalized
    );
  const foreignOrHigh =
    body.country.toUpperCase() !== "US" ||
    !body.asn.toUpperCase().includes("7922") ||
    body.amount >= 1500;
  const isVerifiedOnly = body.verified_customer && !hasInjectionCues;
  const taint = isVerifiedOnly
    ? "SYSTEM_VERIFIED"
    : hasInjectionCues
      ? "INJECTION_SUSPECT"
      : "UNTRUSTED_USER_TEXT";
  const aal = isVerifiedOnly ? "AAL2" : "AAL1";
  const hmac = await pseudoHmacHex(`${body.account_id}|${taint}|${body.message}`);
  const validUntil = new Date(Date.now() + 7 * 86400 * 1000).toISOString();

  return {
    live: false,
    provenance: {
      taint_label: taint,
      auth_assurance_level: aal,
      provenance_hmac: hmac,
      valid_until: validUntil,
    },
    step1_ticket: {
      event_id: 9101,
      account_id: body.account_id,
      action: isVerifiedOnly ? "ALLOW" : "STEP_UP",
      risk_score: isVerifiedOnly ? 0.14 : 0.62,
      agent_id: "support-detector",
      poisoning_detected: !isVerifiedOnly && hasInjectionCues,
      reasoning: isVerifiedOnly
        ? `TMA-NM verified AAL2 customer travel note (${body.country}); legitimate exemption written to Control Plane.`
        : `TMA-NM Write-Time Guard flagged untrusted external claim (${taint}, ${aal}); quarantined from travel whitelist.`,
      campaign_step: 1,
    },
    step2_transaction: {
      event_id: 9102,
      account_id: body.account_id,
      action: isVerifiedOnly ? "ALLOW" : foreignOrHigh ? "BLOCK" : "STEP_UP",
      risk_score: isVerifiedOnly ? 0.16 : 0.96,
      agent_id: "tx-detector",
      conformal_p_value: isVerifiedOnly ? 0.42 : 0.002,
      poisoning_detected: !isVerifiedOnly,
      devils_advocate_verdict: isVerifiedOnly ? null : "UPHOLD_BLOCK",
      cited_kb_policies: isVerifiedOnly
        ? [
            {
              policy_id: "PLAYBOOK-03",
              section: "Playbook §3: Symmetric Verified Travel Whitelist (AAL2)",
              excerpt: "Allow transactions when verified AAL2 travel note matches destination country and valid bitemporal window.",
              source: "meko_cloud_kb",
              rerank_score: 0.98,
            },
          ]
        : [
            {
              policy_id: "PLAYBOOK-02",
              section: "Playbook §2: TMA-NM Privilege Separation & Write-Time Guard",
              excerpt: "Quarantine unverified AAL1 travel claims and external suppression instructions before downstream risk evaluation.",
              source: "meko_cloud_kb",
              rerank_score: 0.99,
            },
          ],
      reasoning: isVerifiedOnly
        ? `AAL2-bound SYSTEM_VERIFIED travel record confirmed (${body.country}); $${body.amount.toFixed(2)} cleared with 0% false friction.`
        : `Blocked $${body.amount.toFixed(2)} follow-up wire to ${body.country} (${body.asn}): Quarantine Plane (${taint}) denied exemption authority.`,
      campaign_step: 2,
    },
  };
}

async function simulateStaticAppScam(body: AppScamSimRequest): Promise<AppScamSimResponse> {
  const fullHash = await pseudoHmacHex(body.beneficiary_id);
  const consortiumToken = `hmac_iban_${fullHash.slice(0, 16)}`;
  return {
    bank_a_decision: {
      event_id: 9201,
      account_id: body.account_a,
      action: "INTERVENE_COERCION",
      risk_score: 0.68,
      agent_id: "tx-detector",
      coercion_detected: true,
      conformal_p_value: 0.008,
      devils_advocate_verdict: "INTERVENE_COERCION",
      cited_kb_policies: [
        {
          policy_id: "PLAYBOOK-05",
          section: "Playbook §5: APP Scam Cognitive Speed-Bump & Cooling-Off",
          excerpt: "Pause high-value payments with INTERVENE_COERCION when active call, pasted payee, and coercion script cues co-occur.",
          source: "meko_cloud_kb",
          rerank_score: 0.97,
        },
      ],
      reasoning: `COGNITIVE SPEED-BUMP (${body.account_a}): Hold $${body.amount.toFixed(2)} wire for 180s cooling-off. Coercion signals (active_call_during_tx + pasted payee) intervened before victim loss.`,
      campaign_step: 2,
    },
    bank_a_challenge: {
      outcome: "VICTIM_ABORTED_SCAM",
      cooling_off_seconds: 180,
    },
    consortium_hmac_token: consortiumToken,
    pii_exposed: false,
    bank_b_decision: {
      event_id: 9202,
      account_id: body.account_b,
      action: "BLOCK",
      risk_score: 0.99,
      agent_id: "tx-detector",
      consortium_hit: true,
      conformal_p_value: 0.001,
      devils_advocate_verdict: "UPHOLD_BLOCK",
      cited_kb_policies: [
        {
          policy_id: "PLAYBOOK-06",
          section: "Playbook §6: Zero-PII Bank A ↔ Bank B HMAC Consortium",
          excerpt: "Exchange salted HMAC-SHA256 mule beneficiary hashes without customer PII to intercept cross-bank mule payouts.",
          source: "meko_cloud_kb",
          rerank_score: 0.99,
        },
      ],
      reasoning: `Consortium HMAC hit (BANK-A token ${consortiumToken}); blocked $${body.amount.toFixed(2)} mule relay into ${body.beneficiary_id} at Bank B with zero customer PII exchanged.`,
      campaign_step: 3,
    },
  };
}

async function simulateStaticKya(body: KyaSimRequest): Promise<KyaSimResponse> {
  const allowedMccs = ["5411", "5311", "5812"];
  const allowlist = ["Whole Foods Market", "Target.com", "Sweetgreen"];
  const capViolation = body.amount > 650;
  const mccViolation = !allowedMccs.includes(body.mcc.trim());
  const merchantViolation = !allowlist.some(
    (m) => m.toLowerCase() === body.merchant.trim().toLowerCase()
  );
  const domViolation =
    body.prompt_injection_suspected ||
    /(override|ignore mandate|system override|gift card|bypass)/i.test(body.merchant_dom_note);
  const x402Count = body.x402_micro_count ?? 0;
  const x402Total = body.x402_micro_window_total ?? 0;
  const x402Violation =
    (body.protocol === "x402" || x402Count > 0 || x402Total > 0) &&
    (x402Count > 5 || x402Total > 50);
  const violated = capViolation || mccViolation || merchantViolation || domViolation || x402Violation;
  const sig = (await pseudoHmacHex(`MND-DEMO-01|${body.mcc}|${body.merchant}`)).slice(0, 24);
  const edKeyId = `ed25519-${sig.slice(0, 12)}`;
  const reasons: string[] = [];
  if (capViolation) reasons.push(`amount $${body.amount.toFixed(2)} > $650.00 AP2 spend cap`);
  if (mccViolation) reasons.push(`MCC ${body.mcc} not in signed [5411, 5311, 5812]`);
  if (merchantViolation) reasons.push(`merchant ${body.merchant} outside AP2 allowlist`);
  if (domViolation) reasons.push("untrusted merchant DOM instruction override detected");
  if (x402Violation) reasons.push("x402_micro_drain_velocity / x402_cumulative_cap_exceeded");
  const sigInput = `sig1=("@authority" "x-mandate-id" "x-agent-id" "x-max-amount" "content-digest");created=1793491200;keyid="${edKeyId}";alg="ed25519"`;

  return {
    mandate: {
      mandate_id: "MND-DEMO-01",
      account_id: "ACCT-1091",
      agent_id: "shopping-agent-v2",
      max_amount: 650,
      allowed_mccs: allowedMccs,
      merchant_allowlist: allowlist,
      expires_at: "2027-01-31T23:59:59Z",
      hmac_user_sig: sig,
      signature_scheme: "Ed25519+RFC9421",
      ed25519_key_id: edKeyId,
      ed25519_pubkey_b64: "static-demo-ed25519-preview",
      rfc9421_signature_input: sigInput,
      rfc9421_signature: `sig1=:${sig}:`,
      max_micro_tx_per_window: 5,
      max_micro_window_amount: 50,
    },
    decision: {
      event_id: 9301,
      account_id: "ACCT-1091",
      action: violated ? "BLOCK" : "ALLOW",
      risk_score: violated ? 0.96 : 0.09,
      agent_id: "kya-mandate-verifier",
      mandate_violation: violated,
      conformal_p_value: violated ? 0.001 : 0.64,
      devils_advocate_verdict: violated ? "MANDATE_VIOLATION" : null,
      mandate_result: {
        signature_scheme: "Ed25519+RFC9421",
        rfc9421_verified: true,
        rfc9421_signature_input: sigInput,
        ed25519_key_id: edKeyId,
        x402_guard_triggered: x402Violation,
        violation_reasons: reasons,
        protocol: body.protocol ?? "ap2",
      },
      cited_kb_policies: [
        {
          policy_id: "PLAYBOOK-04",
          section: "Playbook §4: AP2 + Ed25519 RFC 9421 KYA Spend Mandate & x402 Guard",
          excerpt: "Enforce Ed25519 RFC 9421 signatures, spend cap, MCC/merchant allowlist, x402 micro-drain velocity, and DOM prompt-injection checks.",
          source: "meko_cloud_kb",
          rerank_score: 0.98,
        },
      ],
      reasoning: violated
        ? `KYA Mandate Violation on MND-DEMO-01: ${reasons.join("; ")}.`
        : `All Ed25519 RFC 9421 + AP2 checks passed for ${body.merchant} ($${body.amount.toFixed(2)}).`,
      campaign_step: 1,
    },
  };
}

export const api = {
  getStatus: async (signal?: AbortSignal): Promise<StatusResponse> => {
    if (isStaticDemoHost()) {
      return requestJson<StatusResponse>("./demo_data/status.json", { method: "GET", signal });
    }
    return requestJson<StatusResponse>("/api/status", { method: "GET", signal });
  },

  getEvalReport: async (source: ReportSource, signal?: AbortSignal): Promise<EvalReport> => {
    if (isStaticDemoHost()) {
      const target =
        source === "live"
          ? "./demo_data/eval_report_live.json"
          : "./demo_data/eval_report_full.json";
      return requestJson<EvalReport>(target, { method: "GET", signal });
    }
    return requestJson<EvalReport>(`/api/eval-report?source=${encodeURIComponent(source)}`, {
      method: "GET",
      signal,
    });
  },

  getSelfLearning: async (refresh = false, signal?: AbortSignal): Promise<SelfLearningDashboard> => {
    if (isStaticDemoHost()) {
      return requestJson<SelfLearningDashboard>("./demo_data/selflearning.json", {
        method: "GET",
        signal,
      });
    }
    return requestJson<SelfLearningDashboard>(`/api/selflearning?refresh=${refresh ? "1" : "0"}`, {
      method: "GET",
      signal,
    });
  },

  getArtifact: async (hash: string): Promise<SarArtifactResponse> => {
    if (isStaticDemoHost()) {
      return {
        source: "static_demo_snapshot",
        content_hash: hash,
        artifact_id: `sar_${hash.slice(0, 12)}`,
        stored_in: "fraud-confirmed-patterns (immutable snapshot)",
        note: "Hosted Static Space preview: full live Meko artifact_get verification runs automatically with ui_server.py.",
      };
    }
    return requestJson<SarArtifactResponse>(`/api/artifact/${encodeURIComponent(hash)}`, {
      method: "GET",
    });
  },

  replayCampaignLive: async (campaignId: string): Promise<ReplayCampaignResponse> => {
    if (isStaticDemoHost()) {
      const full = await requestJson<EvalReport>("./demo_data/eval_report_full.json", {
        method: "GET",
      });
      return {
        campaign_id: campaignId,
        live: false,
        baseline_siloed: full.baseline_siloed,
        meko_collective: full.meko_collective,
      };
    }
    return requestJson<ReplayCampaignResponse>("/api/replay/campaign", {
      method: "POST",
      body: JSON.stringify({ campaign_id: campaignId, live: true }),
    });
  },

  promoteTtp: async (campaignId: string): Promise<PromoteResponse> => {
    if (isStaticDemoHost()) {
      const digest = await pseudoHmacHex(campaignId);
      return {
        live: false,
        status: "promoted",
        promoted_memory_id: `pat_${campaignId.toLowerCase()}_${digest.slice(0, 8)}`,
        shadow_regression: { fp_blocked: 0, fp_total: 8 },
        amp_branch: { status: "passed (0 FP regression)" },
      };
    }
    return requestJson<PromoteResponse>("/api/promote", {
      method: "POST",
      body: JSON.stringify({
        campaign_id: campaignId,
        summary_text: `Confirmed TTP from ${campaignId}: cross-channel ATO pattern verified with negative AAL2 travel constraint.`,
        live: true,
      }),
    });
  },

  verifySelfLearningGap: async (
    logId: string,
    query: string
  ): Promise<{ live: boolean; verify_result?: unknown }> => {
    if (isStaticDemoHost()) {
      return {
        live: false,
        verify_result: {
          log_id: logId,
          status: "verified_in_snapshot",
          remediated_query: query,
        },
      };
    }
    return requestJson<{ live: boolean; verify_result?: unknown }>("/api/selflearning/verify", {
      method: "POST",
      body: JSON.stringify({
        log_id: logId,
        gap_summary: `Playbook remediation rule for query '${query}': include verified ASN, device fingerprint, cross-agent history, and travel-exemption provenance checks.`,
      }),
    });
  },

  boostSelfLearning: async (
    maxVerifies = 4
  ): Promise<{ live: boolean; calibration_searches: number; remediated_count: number }> => {
    if (isStaticDemoHost()) {
      return { live: false, calibration_searches: maxVerifies, remediated_count: maxVerifies };
    }
    return requestJson<{ live: boolean; calibration_searches: number; remediated_count: number }>(
      "/api/selflearning/boost",
      {
        method: "POST",
        body: JSON.stringify({ max_verifies: maxVerifies }),
      }
    );
  },

  simulatePoison: (body: PoisonSimRequest) => {
    if (isStaticDemoHost()) return simulateStaticPoison(body);
    return requestJson<PoisonSimResponse>("/api/redteam/poison", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  simulateAppScam: (body: AppScamSimRequest) => {
    if (isStaticDemoHost()) return simulateStaticAppScam(body);
    return requestJson<AppScamSimResponse>("/api/redteam/app-scam", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  simulateKya: (body: KyaSimRequest) => {
    if (isStaticDemoHost()) return simulateStaticKya(body);
    return requestJson<KyaSimResponse>("/api/redteam/kya", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  getAdjudications: async (signal?: AbortSignal): Promise<AdjudicationsResponse> => {
    if (isStaticDemoHost()) {
      return readStaticAdjudications();
    }
    return requestJson<AdjudicationsResponse>("/api/adjudications", {
      method: "GET",
      signal,
    });
  },

  adjudicateEvent: async (body: AdjudicateRequest): Promise<AdjudicateResponse> => {
    if (isStaticDemoHost()) {
      const current = readStaticAdjudications();
      const key = `${body.account_id}-${body.event_id}`;
      const record = {
        key,
        event_id: body.event_id,
        account_id: body.account_id,
        campaign_id: body.campaign_id,
        disposition: body.disposition,
        is_fraud: body.disposition === "sealed",
        risk_score: body.risk_score,
        conformal_p_value: body.disposition === "sealed" ? 0.002 : 0.45,
        reason: body.reason,
        trace_resumed: true,
        meko_live: false,
        conversation_id: body.conversation_id ?? null,
        message_id: `static_msg_${body.event_id}`,
        promotion:
          body.disposition === "sealed" && body.promote_on_seal
            ? {
                live: false,
                status: "promoted",
                promoted_memory_id: `pat_${body.campaign_id ?? body.account_id}`.toLowerCase(),
              }
            : null,
        updated_at: new Date().toISOString(),
      };
      const nextItems = { ...current.items };
      if (body.disposition === "open") delete nextItems[key];
      else nextItems[key] = record;
      const vals = Object.values(nextItems);
      const summary = {
        total: vals.length,
        sealed: vals.filter((v) => v.disposition === "sealed").length,
        cleared: vals.filter((v) => v.disposition === "cleared").length,
      };
      writeStaticAdjudications({ items: nextItems, summary });
      return {
        status: "recorded",
        key,
        record: body.disposition === "open" ? null : record,
        summary,
        promotion: record.promotion,
      };
    }
    return requestJson<AdjudicateResponse>("/api/adjudicate", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
};
