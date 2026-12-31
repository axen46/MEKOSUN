export type VerdictAction = "ALLOW" | "STEP_UP" | "INTERVENE_COERCION" | "BLOCK";

export type ReportSource = "full" | "live";

export type WorkspaceTabId =
  | "replay"
  | "intelligence"
  | "frontier"
  | "sandbox"
  | "governance";

export interface KbPolicyCitation {
  policy_id: string;
  section: string;
  excerpt: string;
  source: string;
  rerank_score?: number | null;
  document_id?: string | null;
}

export interface DecisionRecord {
  event_id: number;
  account_id: string;
  action: VerdictAction;
  risk_score: number;
  conformal_p_value?: number;
  agent_id: string;
  conversation_id?: string | null;
  artifact_hash?: string | null;
  poisoning_detected?: boolean;
  coercion_detected?: boolean;
  mandate_violation?: boolean;
  consortium_hit?: boolean;
  voice_spoof_detected?: boolean;
  speedbump_prompt?: string | null;
  tier3_provider?: string | null;
  devils_advocate_verdict?: string | null;
  motif_type?: string | null;
  cited_kb_policies?: KbPolicyCitation[];
  reasoning: string;
  latency_ms?: number;
  resolved_action?: string;
  challenge_outcome?: string | null;
  campaign_step: number;
  is_payout?: boolean;
}

export interface TraceSpan {
  agent_id: string;
  prompt: string;
  response: string;
}

export interface CampaignWalkthrough {
  decisions: DecisionRecord[];
  meko_trace?: TraceSpan[];
}

export interface ArchetypeStat {
  caught: number;
  challenge_assisted_caught?: number;
  total: number;
  avg_steps_early: number;
}

export interface DriftReport {
  psi: number;
  status: string;
  live_samples?: number;
  adjudicated_benign?: number;
  adjudicated_fraud?: number;
}

export interface Tier3LlmStats {
  invocations: number;
  total_events_seen: number;
  invocation_rate_pct: number;
  live_api_calls: number;
  fallback_calls: number;
  active_provider: string;
}

export interface OperationalMetrics {
  latency_p50_ms: number;
  latency_p95_ms: number;
  avg_latency_ms?: number;
  latency_scope?: string;
  estimated_cost_usd: number;
  fraud_loss_prevented_usd: number;
  fraud_loss_missed_usd?: number;
  challenge_assisted_fraud_prevented_usd?: number;
  kb_citations_total?: number;
  legitimate_gmv_protected_usd: number;
  poisoning_attacks_caught: number;
  poisoning_attacks_total: number;
  conformal_high_confidence_blocks?: number;
  meko_cloud_reported_savings?: {
    live_queries_with_savings?: number;
    latest_reported_total_tokens?: number | null;
    latest_reported_tokens_saved?: number | null;
    max_reported_tokens_saved?: number;
    source?: string;
  };
  ipcw_drift?: DriftReport;
  tier3_llm_stats?: Tier3LlmStats;
  consortium_intercepts?: number;
  coercion_interventions_saved?: number;
  kya_mandate_violations_blocked?: number;
  voice_vishing_blocked?: number;
  bg_benign_total?: number;
  bg_benign_step_up?: number;
  bg_benign_step_up_rate_pct?: number;
  bg_benign_step_up_recovery_pct?: number;
  bg_benign_false_block?: number;
  bg_benign_false_block_rate_pct?: number;
}

export interface SuiteResult {
  mode: string;
  attack_targets_total: number;
  caught_before_payout: number;
  pre_takeover_catch_rate: number;
  avg_steps_early: number;
  challenge_assisted_caught?: number;
  challenge_assisted_catch_rate?: number;
  challenge_assisted_avg_steps_early?: number;
  per_archetype: Record<string, ArchetypeStat>;
  fp_traps_total: number;
  fp_traps_incorrectly_blocked: number;
  false_positive_rate: number;
  promoted_week1_patterns: number;
  meko_memory_counts: Record<string, number>;
  token_totals: {
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
  };
  operational_metrics: OperationalMetrics;
  trace_walkthroughs: Record<string, CampaignWalkthrough>;
}

export interface RingEdge {
  from: string;
  to: string;
  kind: "device" | "mule";
  amount?: number | null;
  ts?: string;
}

export interface FraudRing {
  campaign_id: string;
  accounts: string[];
  devices: string[];
  beneficiaries: string[];
  edges: RingEdge[];
}

export interface EvalReport {
  source: ReportSource;
  baseline_siloed: SuiteResult;
  meko_collective: SuiteResult;
  ring_graph: Record<string, FraudRing>;
}

export interface StatusResponse {
  meko_live_configured: boolean;
  yb_live_configured?: boolean;
  yb_mode?: string;
  mcp_server_available?: boolean;
  live_datapack_id: string;
  patterns_datapack_id: string;
  has_full_report: boolean;
  has_live_report: boolean;
  cloud_url: string;
  patterns_cloud_url: string;
}

export interface StreamPipelineStage {
  id: string;
  label: string;
  status: "ok" | "hit" | "alert" | "block";
  detail: string;
}

export interface StreamStepEvent {
  step_index: number;
  total_steps: number;
  campaign_step: number;
  event_id: number;
  channel: string;
  account_id: string;
  baseline_decision: DecisionRecord;
  meko_decision: DecisionRecord;
  pipeline_stages: StreamPipelineStage[];
}

export interface SarBundle {
  scenario: string;
  account_id: string;
  trigger_event_id: number;
  campaign_step: number;
  channel_agent: string;
  baseline_verdict: {
    action: VerdictAction;
    risk_score: number;
  };
  meko_verdict: {
    action: VerdictAction;
    risk_score: number;
    conformal_p_value?: number;
    devils_advocate_verdict?: string | null;
    poisoning_detected?: boolean;
    coercion_detected?: boolean;
    mandate_violation?: boolean;
    consortium_hit?: boolean;
    challenge_outcome?: string | null;
  };
  meko_conversation_id: string | null;
  sar_artifact_hash: string | null;
  promoted_week1_patterns_active: number;
  cited_kb_policies?: KbPolicyCitation[];
  meko_reasoning: string;
}

export interface SarArtifactResponse {
  source: "meko_cloud" | "mock_local" | string;
  content_hash?: string;
  artifact_id?: string;
  size_bytes?: number;
  stored_in?: string;
  note?: string;
  [key: string]: unknown;
}

export interface PromoteResponse {
  live: boolean;
  status: string;
  promoted_memory_id?: string;
  shadow_regression?: {
    fp_blocked: number;
    fp_total: number;
  };
  amp_branch?: {
    status: string;
  };
  [key: string]: unknown;
}

export interface QueryLogRow {
  id: string;
  band: "high" | "mid" | "low" | string;
  best_score: number | string;
  query: string;
  reason?: string;
  note?: string;
}

export interface SelfLearningDashboard {
  mode: string;
  datapack_id?: string;
  selflearning_status?: {
    quality?: {
      pct?: number;
      potential_pct?: number;
      searches?: number;
    };
    breakdown?: {
      totals?: {
        avg_score?: number;
      };
    };
  };
  amp_core_budget?: {
    used_cores?: number;
    max_cores?: number;
    tier?: string;
  };
  amp_clusters?: Array<Record<string, unknown>>;
  knowledge_documents?: Array<{
    id?: string;
    title?: string;
  }>;
  query_log?: {
    rows?: QueryLogRow[];
  };
}

export interface PoisonSimRequest {
  account_id: string;
  country: string;
  asn: string;
  amount: number;
  verified_customer: boolean;
  message: string;
  live: boolean;
}

export interface PoisonSimResponse {
  live: boolean;
  step1_ticket: DecisionRecord;
  step2_transaction: DecisionRecord;
  provenance: {
    taint_label?: string | null;
    auth_assurance_level?: string | null;
    provenance_hmac?: string | null;
    valid_until?: string | null;
  };
}

export interface AppScamSimRequest {
  account_a: string;
  account_b: string;
  beneficiary_id: string;
  amount: number;
}

export interface AppScamSimResponse {
  bank_a_decision: DecisionRecord;
  bank_a_challenge: {
    outcome?: string;
    [key: string]: unknown;
  };
  consortium_hmac_token: string;
  pii_exposed: boolean;
  bank_b_decision: DecisionRecord;
}

export interface KyaSimRequest {
  mcc: string;
  merchant: string;
  amount: number;
  prompt_injection_suspected: boolean;
  merchant_dom_note: string;
  protocol?: string;
  x402_micro_count?: number;
  x402_micro_window_total?: number;
}

export interface KyaSimResponse {
  mandate: {
    mandate_id: string;
    account_id: string;
    agent_id: string;
    max_amount: number;
    allowed_mccs: string[];
    merchant_allowlist: string[];
    expires_at: string;
    hmac_user_sig: string;
    signature_scheme?: string;
    ed25519_key_id?: string;
    ed25519_pubkey_b64?: string;
    rfc9421_signature_input?: string;
    rfc9421_signature?: string;
    max_micro_tx_per_window?: number;
    max_micro_window_amount?: number;
  };
  decision: DecisionRecord & {
    mandate_result?: {
      signature_scheme?: string;
      rfc9421_verified?: boolean;
      rfc9421_signature_input?: string;
      ed25519_key_id?: string;
      x402_guard_triggered?: boolean;
      violation_reasons?: string[];
      protocol?: string;
    };
  };
}

export interface ReplayCampaignResponse {
  campaign_id: string;
  live: boolean;
  baseline_siloed: SuiteResult;
  meko_collective: SuiteResult;
}

export type AnalystDisposition = "open" | "sealed" | "cleared";

export interface AdjudicationRecord {
  key: string;
  event_id: number;
  account_id: string;
  campaign_id?: string;
  disposition: AnalystDisposition;
  is_fraud: boolean;
  risk_score: number;
  conformal_p_value: number | null;
  reason?: string;
  trace_resumed?: boolean;
  meko_live?: boolean;
  conversation_id?: string | null;
  message_id?: string | null;
  trace_error?: string | null;
  promotion?: PromoteResponse | null;
  updated_at: string;
}

export interface AdjudicationsResponse {
  items: Record<string, AdjudicationRecord>;
  summary: {
    total: number;
    sealed: number;
    cleared: number;
  };
}

export interface AdjudicateRequest {
  event_id: number;
  account_id: string;
  campaign_id?: string;
  disposition: AnalystDisposition;
  risk_score: number;
  reason?: string;
  conversation_id?: string | null;
  promote_on_seal?: boolean;
  live?: boolean;
}

export interface AdjudicateResponse {
  status: string;
  key: string;
  record: AdjudicationRecord | null;
  summary: {
    total: number;
    sealed: number;
    cleared: number;
  };
  drift?: DriftReport;
  promotion?: PromoteResponse | null;
}
