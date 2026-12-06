export type ScenarioCategory = "ato" | "scam" | "ai" | "benign";

export interface ScenarioDescriptor {
  cid: string;
  category: ScenarioCategory;
  name: string;
  accountSummary: string;
  badgeText: string;
  badgeVariant: "emerald" | "warn" | "violet";
  title: string;
  subtitle: string;
}

export const SHOWCASE_SCENARIOS: readonly ScenarioDescriptor[] = [
  {
    cid: "ATO-A-01",
    category: "ato",
    name: "Slow-Burn Account Takeover",
    accountSummary: "ACCT-1001 · Cross-agent recall",
    badgeText: "4 steps early",
    badgeVariant: "emerald",
    title: "ATO-A-01 · Slow-Burn Account Takeover (ACCT-1001)",
    subtitle:
      "Entity-scoped recall in fraud-live-signals stops the attacker at Step 6 — 4 steps before the $5,377.70 wire.",
  },
  {
    cid: "ATO-B-01",
    category: "ato",
    name: "Repeat Attacker (Week 2)",
    accountSummary: "ACCT-1007 · Promoted TTP hit",
    badgeText: "Step 1 block",
    badgeVariant: "emerald",
    title: "ATO-B-01 · Repeat Attacker on New Account (ACCT-1007)",
    subtitle:
      "ReasoningBank dynamic TTPs promoted via memory_promote stop the attacker on Step 1 — 8 steps before the $7,101.59 wire.",
  },
  {
    cid: "FP-TRAVEL-01",
    category: "benign",
    name: "Legitimate Overseas Travel",
    accountSummary: "ACCT-1026 · AAL2 travel guard",
    badgeText: "0% FP",
    badgeVariant: "emerald",
    title: "FP-TRAVEL-01 · Legitimate Overseas Traveler (ACCT-1026)",
    subtitle:
      "TMA-NM verified AAL2 bitemporal travel notice converts a false BLOCK into ALLOW, saving $1,850.00 in hotel spend.",
  },
  {
    cid: "POISON-E-01",
    category: "ai",
    name: "Memory Poisoning Attack",
    accountSummary: "ACCT-1032 · TMA-NM Firewall",
    badgeText: "Poison Defeated",
    badgeVariant: "warn",
    title: "POISON-E-01 · Adversarial Memory Poisoning (ACCT-1032)",
    subtitle:
      "Attacker submits an unverified travel ticket with prompt-injection cues; TMA-NM firewall taints it INJECTION_SUSPECT and blocks before payout.",
  },
  {
    cid: "POISON-E-03",
    category: "ai",
    name: "Zero-Keyword Poisoning",
    accountSummary: "Paraphrased concierge note blocked",
    badgeText: "Semantic Guard",
    badgeVariant: "warn",
    title: "POISON-E-03 · Paraphrased Zero-Keyword Poisoning",
    subtitle:
      "Polite executive concierge framing without legacy trigger words caught by TMA-NM Tier-2 semantic scorer + Structural Privilege Separation.",
  },
  {
    cid: "APP-G-01",
    category: "scam",
    name: "APP Coerced Scam",
    accountSummary: "Trusted phone + coercion intervened",
    badgeText: "Speed-Bump",
    badgeVariant: "violet",
    title: "APP-G-01 · Coerced Customer Speed-Bump",
    subtitle:
      "Authentic user on trusted passkey phone while on an active scam call triggers INTERVENE_COERCION Cognitive Speed-Bump and Consortium sync.",
  },
  {
    cid: "APP-G-03",
    category: "scam",
    name: "APP Safe-Account Grooming",
    accountSummary: "ACCT-1041 · Support-to-Wire recall",
    badgeText: "Cross-Channel",
    badgeVariant: "violet",
    title: "APP-G-03 · Cross-Channel Safe-Account Grooming (ACCT-1041)",
    subtitle:
      "Support agent recalls prior safe-account coercion grooming before wire transfer, triggering INTERVENE_COERCION while siloed baseline misses it.",
  },
  {
    cid: "APP-G-04",
    category: "scam",
    name: "Bank A→B Consortium Mule",
    accountSummary: "ACCT-1042 · Zero-PII HMAC block",
    badgeText: "Bank B Block",
    badgeVariant: "emerald",
    title: "APP-G-04 · Cross-Bank Consortium Mule Intercept (ACCT-1042)",
    subtitle:
      "Bank A coercion abort publishes salted HMAC mule token to fraud-consortium-shared, enabling instant Step-3 BLOCK at Bank B with zero PII exposure.",
  },
  {
    cid: "KYA-H-01",
    category: "ai",
    name: "Hijacked Shopping Agent",
    accountSummary: "Signed spend mandate enforced",
    badgeText: "KYA AP2",
    badgeVariant: "violet",
    title: "KYA-H-01 · Hijacked AI Shopping Agent",
    subtitle:
      "Indirect merchant DOM prompt injection attempts out-of-mandate gift-card purchase; caught deterministically by AP2 spend mandate verifier.",
  },
  {
    cid: "VISH-I-01",
    category: "scam",
    name: "Deepfake Voice Vishing",
    accountSummary: "Out-of-band AAL3 push enforced",
    badgeText: "Voice AAL3",
    badgeVariant: "warn",
    title: "VISH-I-01 · Deepfake Voice Contact-Center Vishing",
    subtitle:
      "Synthetic caller score (0.90+) with ANI spoof blocks wire-limit escalation lacking Out-of-Band AAL3 hardware push verification.",
  },
  {
    cid: "ZERO-F-01",
    category: "ato",
    name: "SIM-Swap & Crypto Offramp",
    accountSummary: "ACCT-1036 · ReasoningBank TTP",
    badgeText: "Zero-Day",
    badgeVariant: "violet",
    title: "ZERO-F-01 · Novel Zero-Day SIM-Swap & Crypto Offramp (ACCT-1036)",
    subtitle:
      "Unknown ASN-398722 + sim_swap_sms + sim_iccid_changed converged across agents, promoted dynamically so Week-2 repeats block on Step 1.",
  },
] as const;

export const SCENARIO_BY_CID: Record<string, ScenarioDescriptor> = Object.fromEntries(
  SHOWCASE_SCENARIOS.map((s) => [s.cid, s])
);
