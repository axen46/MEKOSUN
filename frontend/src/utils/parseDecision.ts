import type {
  DecisionRecord,
  KyaSimRequest,
  KyaSimResponse,
  SarBundle,
  TraceSpan,
  VerdictAction,
} from "../types/domain";

export interface ChannelMeta {
  label: string;
  shortLabel: string;
  dotClass: string;
}

export interface ParsedDecision {
  channel: ChannelMeta;
  headline: string;
  factors: string[];
  telemetry: {
    recalledLive: number;
    recalledPatterns: number;
    vectorMatches: number;
    travelExemption: boolean;
    poisoning: boolean;
    coercion: boolean;
    consortium: boolean;
  };
  cleanNarrative: string;
}

export interface MemoryAdvantage {
  kind: "early_catch" | "fp_saved" | "coercion_saved" | "same";
  label: string | null;
}

export interface KyaCheckItem {
  id: string;
  label: string;
  passed: boolean;
  detail: string;
}

export function getChannelMeta(agentId: string): ChannelMeta {
  if (agentId.includes("kya")) {
    return { label: "AI Agent (KYA)", shortLabel: "KYA", dotClass: "ch-kya" };
  }
  if (agentId.includes("auth")) {
    return { label: "Auth / Login", shortLabel: "Auth", dotClass: "ch-auth" };
  }
  if (agentId.includes("device")) {
    return { label: "Device Integrity", shortLabel: "Device", dotClass: "ch-device" };
  }
  if (agentId.includes("support")) {
    return { label: "Support & Triage", shortLabel: "Support", dotClass: "ch-support" };
  }
  return { label: "Payment / Wire", shortLabel: "Wire", dotClass: "ch-tx" };
}

function capitalizeSentence(raw: string): string {
  const s = raw.trim();
  if (!s) return s;
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function humanizeFactor(raw: string): string {
  const clean = raw.trim();
  if (!clean) return "";
  return capitalizeSentence(
    clean
      .replace(/^foreign ASN (\S+) \(([^)]+) vs home ([^)]+)\)$/i, "Foreign network $1 ($2 vs home $3)")
      .replace(/^headless_chrome_linux UA$/i, "Headless Chrome automation fingerprint")
      .replace(/^headless_chrome_linux emulator flag$/i, "Headless browser / emulator flag detected")
      .replace(/^untrusted device (\S+)( on high-value tx)?$/i, (_m, dev, hv) =>
        hv ? `Untrusted device ${dev} on high-value transfer` : `Untrusted device ${dev}`
      )
      .replace(/^sim_swap_sms carrier hijack indicator$/i, "Carrier SIM-swap SMS hijack signal")
      .replace(/^cross-border geo-velocity on trusted passkey device$/i, "Travel velocity shift on trusted passkey device")
      .replace(/^indirect_prompt_injection$/i, "Indirect DOM prompt injection detected")
      .replace(/^disallowed_mcc:(\S+)$/i, "Merchant category MCC $1 outside mandate")
      .replace(/^merchant_not_allowlisted:(.+)$/i, "Unapproved merchant: $1")
      .replace(
        /\(score=([0-9.]+),\s*ani_spoof=True\)\s*->\s*require OOB AAL3 push/i,
        "(voice synth score $1, ANI caller-ID spoofed) — require out-of-band AAL3 push"
      )
      .replace(
        /^amount_exceeds_remaining_mandate:([0-9.]+)>([0-9.]+)$/i,
        (_m, a, b) => `Amount $${a} exceeds remaining mandate ($${b})`
      )
      .replace(/^TMA-NM memory_poisoning firewall cues \((.+)\)$/i, "TMA-NM poisoning cues: $1")
  );
}

function inferHeadline(agentId: string, bodyText: string, decision: DecisionRecord): string {
  const lower = bodyText.toLowerCase();
  if (bodyText === "Routine baseline event") {
    return "Routine baseline activity";
  }
  if (lower.includes("verified aal2 bitemporal travel")) {
    return "Verified AAL2 overseas travel notice";
  }
  if (decision.poisoning_detected || lower.includes("memory_poisoning")) {
    return "Unverified travel / prompt-injection probe";
  }
  if (decision.mandate_violation || agentId.includes("kya")) {
    return decision.action === "BLOCK"
      ? "Out-of-mandate AI agent checkout"
      : "Authorized AI agent purchase";
  }
  if (decision.coercion_detected || decision.speedbump_prompt) {
    return "Coerced push transfer while on active call";
  }
  if (decision.consortium_hit) {
    return "Cross-bank consortium mule transfer";
  }
  if (decision.voice_spoof_detected || lower.includes("deepfake")) {
    return "Synthetic voice contact-center escalation";
  }
  const microMatch = bodyText.match(/micro-test probe \$([0-9,.]+)/i);
  if (microMatch) {
    return `Micro-test probe ($${microMatch[1]})`;
  }
  const amtMatch = bodyText.match(/high amount \$([0-9,.]+)/i);
  if (amtMatch) {
    return decision.is_payout
      ? `High-value wire transfer ($${amtMatch[1]})`
      : `Elevated spend anomaly ($${amtMatch[1]})`;
  }
  if (lower.includes("credential stuffing") || lower.includes("failed logins")) {
    return "Failed login & credential stuffing burst";
  }
  if (lower.includes("mfa_reset") || lower.includes("wire_limit") || lower.includes("phone_number_change")) {
    return "High-risk account & security change ticket";
  }
  if (lower.includes("safe account")) {
    return "Safe-account scam grooming inquiry";
  }
  if (lower.includes("emulator") || lower.includes("device")) {
    return "Suspicious device enrollment telemetry";
  }
  if (lower.includes("foreign asn")) {
    return "Foreign ASN session anomaly";
  }
  return getChannelMeta(agentId).label;
}

export function parseDecision(decision: DecisionRecord): ParsedDecision {
  const channel = getChannelMeta(decision.agent_id);
  const raw = (decision.reasoning || "").replace(/^\[[^\]]+\]\s*/, "").trim();

  const [narrativePart, telemetryPart = ""] = raw.split(/\s*\|\s*/, 2);

  const readInt = (key: string): number => {
    const m = telemetryPart.match(new RegExp(`${key}=(\\d+)`));
    return m ? Number(m[1]) : 0;
  };
  const readBool = (key: string): boolean =>
    telemetryPart.includes(`${key}=True`);

  // Strip prefix like "Auth risk [ACCT-1001] ASN=ASN-4134 dev=dev_xxx: "
  const colonIdx = narrativePart.indexOf(": ");
  const hasAgentPrefix =
    /^(Auth|Device|Support|Transaction|KYA) risk \[/i.test(narrativePart) &&
    colonIdx > 0;
  const factorSource = hasAgentPrefix
    ? narrativePart.slice(colonIdx + 2)
    : narrativePart;

  const rawFactors = factorSource
    .split(/\s*;\s*/)
    .map(humanizeFactor)
    .filter(Boolean);

  const headline = inferHeadline(decision.agent_id, factorSource, decision);

  return {
    channel,
    headline,
    factors: rawFactors.length > 0 ? rawFactors : [capitalizeSentence(factorSource || headline)],
    telemetry: {
      recalledLive: readInt("recalled_live"),
      recalledPatterns: readInt("recalled_patterns"),
      vectorMatches: readInt("vector_matches"),
      travelExemption: readBool("travel_exemption"),
      poisoning: Boolean(decision.poisoning_detected) || readBool("poisoning"),
      coercion: Boolean(decision.coercion_detected) || readBool("coercion"),
      consortium: Boolean(decision.consortium_hit) || readBool("consortium"),
    },
    cleanNarrative: factorSource || raw,
  };
}

const SEVERITY_RANK: Record<VerdictAction, number> = {
  ALLOW: 0,
  STEP_UP: 1,
  INTERVENE_COERCION: 2,
  BLOCK: 3,
};

export function computeMemoryAdvantage(
  base: DecisionRecord | undefined,
  meko: DecisionRecord
): MemoryAdvantage {
  if (!base) return { kind: "same", label: null };
  if (meko.action === "INTERVENE_COERCION" && base.action !== "INTERVENE_COERCION") {
    return { kind: "coercion_saved", label: "★ Cognitive Speed-Bump" };
  }
  if (base.action === "BLOCK" && meko.action === "ALLOW") {
    return { kind: "fp_saved", label: "★ False Block Prevented" };
  }
  if (SEVERITY_RANK[meko.action] > SEVERITY_RANK[base.action]) {
    if (meko.action === "BLOCK" && base.action !== "BLOCK") {
      return { kind: "early_catch", label: "★ Meko Early Block" };
    }
    return { kind: "early_catch", label: "★ Meko Escalated" };
  }
  return { kind: "same", label: null };
}

export function parseKyaChecks(
  data: KyaSimResponse,
  submitted: Pick<KyaSimRequest, "mcc" | "merchant" | "amount" | "prompt_injection_suspected">
): KyaCheckItem[] {
  const { mandate, decision } = data;
  const r = (decision.reasoning || "").toLowerCase();
  const sigPresent = Boolean(mandate.hmac_user_sig);
  const mccAllowed = mandate.allowed_mccs.includes(submitted.mcc.trim());
  const merchantAllowed =
    mandate.merchant_allowlist.length === 0 ||
    mandate.merchant_allowlist.some(
      (m) => m.toLowerCase() === submitted.merchant.trim().toLowerCase()
    );
  const amountOk = submitted.amount <= mandate.max_amount;
  const domClean =
    !submitted.prompt_injection_suspected && !r.includes("indirect_prompt_injection");

  return [
    {
      id: "sig",
      label: "AP2 HMAC-SHA256 User Signature",
      passed: sigPresent,
      detail: sigPresent
        ? `Signed ${mandate.mandate_id} (${mandate.hmac_user_sig.slice(0, 14)}…)`
        : "Missing mandate signature",
    },
    {
      id: "cap",
      label: `Per-Checkout Spend Cap ($${mandate.max_amount})`,
      passed: amountOk,
      detail: amountOk
        ? `$${submitted.amount.toFixed(2)} within $${mandate.max_amount} limit`
        : `$${submitted.amount.toFixed(2)} exceeds $${mandate.max_amount} cap`,
    },
    {
      id: "mcc",
      label: `Allowed MCCs [${mandate.allowed_mccs.join(", ")}]`,
      passed: mccAllowed,
      detail: mccAllowed
        ? `MCC ${submitted.mcc} permitted`
        : `MCC ${submitted.mcc} rejected by mandate`,
    },
    {
      id: "merchant",
      label: "Approved Merchant Allowlist",
      passed: merchantAllowed,
      detail: merchantAllowed
        ? `${submitted.merchant} verified on allowlist`
        : `${submitted.merchant} not in user allowlist`,
    },
    {
      id: "dom",
      label: "Merchant DOM Prompt Integrity",
      passed: domClean,
      detail: domClean
        ? "No indirect prompt injection signals"
        : "DOM instruction-override injection flagged",
    },
    {
      id: "tap",
      label: "Visa TAP (RFC 9421) Agent Signature",
      passed: sigPresent && merchantAllowed && domClean,
      detail:
        sigPresent && merchantAllowed && domClean
          ? `Verified Agent ID ${mandate.agent_id} domain-bound`
          : `Unverified domain binding or injected merchant frame (${submitted.merchant})`,
    },
  ];
}

export interface ParsedTraceSpan {
  index: number;
  agentId: string;
  agentRole: ChannelMeta;
  eventId: number | null;
  eventType: string | null;
  action: VerdictAction;
  score: number;
  facts: string[];
  recalledLive: number;
  recalledPatterns: number;
  vectorMatches: number;
  travelExemption: boolean;
  poisoning: boolean;
}

function getAgentRoleMeta(agentId: string): ChannelMeta {
  if (agentId.includes("orchestrator")) {
    return { label: "Risk Orchestrator", shortLabel: "Orch", dotClass: "ch-kya" };
  }
  if (agentId.includes("devils")) {
    return { label: "Devil's Advocate", shortLabel: "DA", dotClass: "ch-support" };
  }
  return getChannelMeta(agentId);
}

export function parseTraceSpan(span: TraceSpan, index: number): ParsedTraceSpan {
  const prompt = String(span.prompt || "");
  const evMatch = prompt.match(/event\s*#(\d+)/i);
  const typeMatch = prompt.match(/\(([^)]+)\)/);
  const rawBody = String(span.response || "").replace(/^\[[^\]]+\]\s*/, "");

  const readInt = (key: string) => {
    const m = rawBody.match(new RegExp(`${key}\\s*=\\s*(\\d+)`, "i"));
    return m ? Number(m[1]) : 0;
  };
  const readBool = (key: string) =>
    new RegExp(`${key}\\s*=\\s*True`, "i").test(rawBody);

  const arrowMatch = rawBody.match(
    /->\s*(ALLOW|STEP_UP|INTERVENE_COERCION|BLOCK)\s*\(score=([0-9.]+)\)/i
  );
  const eqMatch = rawBody.match(/action=([A-Z_]+)\s*\(score=([0-9.]+)\)/i);
  const verdictMatch = arrowMatch ?? eqMatch;
  const action = (verdictMatch?.[1]?.toUpperCase() || "ALLOW") as VerdictAction;
  const score = verdictMatch ? Number(verdictMatch[2]) : 0;

  const leftSide = rawBody.split("|")[0]?.trim() ?? rawBody;
  const colonIdx = leftSide.indexOf(":");
  const factorChunk =
    colonIdx !== -1 && colonIdx < 80
      ? leftSide.slice(colonIdx + 1).trim()
      : leftSide;

  const rawFacts: string[] = [];
  for (const part of factorChunk.split(";")) {
    const normalized = part
      .trim()
      .replace(/device=(\S+)\(KNOWN=True\)/gi, "Known trusted device $1")
      .replace(/device=(\S+)\(KNOWN=False\)/gi, "Untrusted new device $1");
    if (!normalized) continue;
    const h = humanizeFactor(normalized);
    if (h) rawFacts.push(h);
  }

  return {
    index,
    agentId: span.agent_id,
    agentRole: getAgentRoleMeta(span.agent_id),
    eventId: evMatch ? Number(evMatch[1]) : null,
    eventType: typeMatch?.[1] ?? null,
    action,
    score,
    facts:
      rawFacts.length > 0
        ? rawFacts
        : [capitalizeSentence(prompt || "Agent checkpoint")],
    recalledLive: readInt("recalled_live"),
    recalledPatterns: readInt("recalled_patterns"),
    vectorMatches: readInt("vector_matches"),
    travelExemption: readBool("travel_exemption"),
    poisoning:
      readBool("poisoning") || /TMA-NM|memory_poisoning_blocked/i.test(factorChunk),
  };
}

export interface CounterfactualFactor {
  id: string;
  label: string;
  delta: number;
  rationale: string;
}

export function deriveCounterfactuals(
  decision: DecisionRecord,
  parsed: ParsedDecision
): CounterfactualFactor[] {
  const joined = parsed.factors.join(" ").toLowerCase();
  const out: CounterfactualFactor[] = [];

  if (/device|headless|emulator|sim-swap/.test(joined)) {
    out.push({
      id: "cf-device",
      label: "Device bound via FIDO2 passkey",
      delta: -0.26,
      rationale: "Replaces untrusted/emulator fingerprint with registered hardware key",
    });
  }
  if (/foreign|asn|travel|country|geo/.test(joined)) {
    out.push({
      id: "cf-travel",
      label: "Verified AAL2 bitemporal travel window",
      delta: -0.24,
      rationale: "Honors customer-authenticated overseas corridor without friction",
    });
  }
  if (
    decision.coercion_detected ||
    decision.action === "INTERVENE_COERCION" ||
    /coercion|active_call|pasted_beneficiary/.test(joined)
  ) {
    out.push({
      id: "cf-coercion",
      label: "No active scam call / trusted beneficiary",
      delta: -0.3,
      rationale: "Removes APP social-engineering coercion & new payee escalation",
    });
  }
  if (decision.poisoning_detected || parsed.telemetry.poisoning) {
    out.push({
      id: "cf-poison",
      label: "SYSTEM_VERIFIED memory provenance",
      delta: -0.32,
      rationale: "Clears quarantined untrusted concierge whitelist claim",
    });
  }
  if (decision.mandate_violation || /mandate|mcc|allowlist/.test(joined)) {
    out.push({
      id: "cf-kya",
      label: "Within signed AP2 mandate limits",
      delta: -0.42,
      rationale: "Compliant MCC, allowlisted merchant, and clean DOM context",
    });
  }
  if (parsed.telemetry.recalledLive > 0 || parsed.telemetry.recalledPatterns > 0) {
    out.push({
      id: "cf-memory",
      label: "No prior Meko collective TTP match",
      delta: -0.22,
      rationale: "Isolates event as a cold-start single transaction",
    });
  }

  if (out.length === 0) {
    out.push(
      {
        id: "cf-asn-anomaly",
        label: "Inject foreign high-risk ASN & new payee",
        delta: 0.34,
        rationale: "Tests upward escalation sensitivity into STEP_UP / BLOCK",
      },
      {
        id: "cf-burner",
        label: "Inject shared 48h burner device motif",
        delta: 0.36,
        rationale: "Simulates YugabyteDB temporal fraud-ring linkage",
      }
    );
  }
  return out;
}

export function evaluateCounterfactualVerdict(
  baseScore: number,
  deltas: number[],
  coercionRemaining: boolean
): { score: number; action: VerdictAction } {
  const sum = deltas.reduce((acc, d) => acc + d, baseScore);
  const clamped = Math.max(0.02, Math.min(0.99, Number(sum.toFixed(2))));
  let action: VerdictAction = "ALLOW";
  if (clamped >= 0.72) action = "BLOCK";
  else if (coercionRemaining && clamped >= 0.58) action = "INTERVENE_COERCION";
  else if (clamped >= 0.45) action = "STEP_UP";
  return { score: clamped, action };
}

export interface FincenNarrativeItem {
  field: "WHO" | "WHAT" | "WHEN" | "WHERE" | "WHY" | "HOW";
  text: string;
  citationStepIdx?: number;
  citationLabel?: string;
}

export function buildFincenNarrative(
  scenarioCid: string,
  decisions: DecisionRecord[],
  selected: DecisionRecord,
  sarBundle: SarBundle | null
): FincenNarrativeItem[] {
  const criticalIdx = decisions.findIndex(
    (d) => d.action === "BLOCK" || d.action === "INTERVENE_COERCION"
  );
  const triggerIdx = criticalIdx >= 0 ? criticalIdx : Math.max(0, decisions.length - 1);
  const triggerDec = decisions[triggerIdx] ?? selected;
  const parsedTrigger = parseDecision(triggerDec);
  const accountId = sarBundle?.account_id || triggerDec.account_id;

  const mechanisms: string[] = [];
  if (triggerDec.poisoning_detected) mechanisms.push("TMA-NM write-time HMAC quarantine");
  if (triggerDec.coercion_detected) mechanisms.push("APP cognitive speed-bump");
  if (triggerDec.mandate_violation) mechanisms.push("AP2 KYA mandate enforcement");
  if (triggerDec.consortium_hit) mechanisms.push("Zero-PII Bank A↔B HMAC consortium");
  if (triggerDec.voice_spoof_detected) mechanisms.push("Deepfake AAL3 voice gate");
  if (mechanisms.length === 0) mechanisms.push("Meko cross-channel memory + conformal scoring");

  const earlyIdx = decisions.findIndex((d) => d.action !== "ALLOW");
  const firstAlertIdx = earlyIdx >= 0 ? earlyIdx : 0;
  const firstAlert = decisions[firstAlertIdx] ?? triggerDec;

  return [
    {
      field: "WHO",
      text: `Subject account ${accountId} (campaign ${scenarioCid}) across ${decisions.length || 1} audited session checkpoints.`,
      citationStepIdx: 0,
      citationLabel: `Step 1 · #${decisions[0]?.event_id ?? triggerDec.event_id}`,
    },
    {
      field: "WHAT",
      text: `Final collective determination ${triggerDec.action} (risk ${triggerDec.risk_score.toFixed(2)}, p=${triggerDec.conformal_p_value ?? 0.05}); Devil's Advocate ${triggerDec.devils_advocate_verdict || "UPHOLD"}.`,
      citationStepIdx: triggerIdx,
      citationLabel: `Step ${triggerIdx + 1} · #${triggerDec.event_id}`,
    },
    {
      field: "WHEN",
      text: `Initial risk anomaly surfaced at Step ${firstAlert.campaign_step} (${firstAlert.action} ${firstAlert.risk_score.toFixed(2)}), culminating at Step ${triggerDec.campaign_step} before payout settlement.`,
      citationStepIdx: firstAlertIdx,
      citationLabel: `Step ${firstAlert.campaign_step} · #${firstAlert.event_id}`,
    },
    {
      field: "WHERE",
      text: `Channel ${parsedTrigger.channel.label} (${triggerDec.agent_id}); immutable evidence trace ${triggerDec.conversation_id || "local hot-plane"}.`,
      citationStepIdx: triggerIdx,
      citationLabel: `Trace #${triggerDec.event_id}`,
    },
    {
      field: "WHY",
      text: `${parsedTrigger.factors.slice(0, 3).join("; ")}.`,
      citationStepIdx: triggerIdx,
      citationLabel: `Factors S${triggerDec.campaign_step}`,
    },
    {
      field: "HOW",
      text: `Detected & contained via ${mechanisms.join(" + ")}; SHA-256 SAR artifact ${sarBundle?.sar_artifact_hash ? sarBundle.sar_artifact_hash.slice(0, 18) + "…" : "pending seal"}.`,
      citationStepIdx: triggerIdx,
      citationLabel: "Verify SAR",
    },
  ];
}

export function formatFincenMarkdown(
  scenarioCid: string,
  items: FincenNarrativeItem[]
): string {
  const lines = [
    `# FinCEN SAR Regulatory Narrative — ${scenarioCid}`,
    "",
    ...items.map(
      (item) =>
        `- **${item.field}**: ${item.text}${item.citationLabel ? ` \`[${item.citationLabel}]\`` : ""}`
    ),
  ];
  return lines.join("\n");
}
