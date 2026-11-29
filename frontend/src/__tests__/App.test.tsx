import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import type { EvalReport, StatusResponse } from "../types/domain";

const MOCK_STATUS: StatusResponse = {
  meko_live_configured: true,
  live_datapack_id: "dp_live",
  patterns_datapack_id: "dp_pat",
  has_full_report: true,
  has_live_report: true,
  cloud_url: "https://cloud.mekodata.ai/datapacks/dp_live",
  patterns_cloud_url: "https://cloud.mekodata.ai/datapacks/dp_pat",
};

const MOCK_REPORT: EvalReport = {
  source: "full",
  baseline_siloed: {
    mode: "baseline_siloed",
    attack_targets_total: 38,
    caught_before_payout: 34,
    pre_takeover_catch_rate: 0.895,
    avg_steps_early: 4.56,
    per_archetype: {
      app_coerced_scam: { caught: 2, total: 4, avg_steps_early: 0 },
      slow_burn_ato: { caught: 6, total: 6, avg_steps_early: 9 },
    },
    fp_traps_total: 8,
    fp_traps_incorrectly_blocked: 5,
    false_positive_rate: 0.625,
    promoted_week1_patterns: 0,
    meko_memory_counts: { dp_live: 0, dp_pat: 0 },
    token_totals: { input_tokens: 320302, output_tokens: 32240, total_tokens: 352542 },
    operational_metrics: {
      latency_p50_ms: 0.004,
      latency_p95_ms: 0.044,
      estimated_cost_usd: 0.0674,
      fraud_loss_prevented_usd: 163297.3,
      fraud_loss_missed_usd: 9023.15,
      legitimate_gmv_protected_usd: 1620,
      poisoning_attacks_caught: 4,
      poisoning_attacks_total: 4,
    },
    trace_walkthroughs: {
      "ATO-A-01": {
        decisions: [
          {
            event_id: 12,
            account_id: "ACCT-1001",
            action: "ALLOW",
            risk_score: 0.28,
            agent_id: "auth-detector",
            reasoning:
              "[baseline_siloed] Auth risk [ACCT-1001] ASN=ASN-4134 dev=dev_atk: foreign ASN ASN-4134 (RU vs home US) | recalled_live=0 vector_matches=0 -> ALLOW (score=0.28)",
            campaign_step: 1,
          },
        ],
      },
      "APP-G-01": {
        decisions: [
          {
            event_id: 497,
            account_id: "ACCT-1039",
            action: "ALLOW",
            risk_score: 0.41,
            agent_id: "tx-detector",
            reasoning: "Trusted device wire allowed in siloed baseline",
            campaign_step: 1,
          },
        ],
      },
    },
  },
  meko_collective: {
    mode: "meko_collective",
    attack_targets_total: 38,
    caught_before_payout: 38,
    pre_takeover_catch_rate: 1.0,
    avg_steps_early: 4.08,
    per_archetype: {
      app_coerced_scam: { caught: 4, total: 4, avg_steps_early: 1 },
      slow_burn_ato: { caught: 6, total: 6, avg_steps_early: 9 },
    },
    fp_traps_total: 8,
    fp_traps_incorrectly_blocked: 0,
    false_positive_rate: 0.0,
    promoted_week1_patterns: 3,
    meko_memory_counts: { dp_live: 312, dp_pat: 3 },
    token_totals: { input_tokens: 138000, output_tokens: 16466, total_tokens: 154466 },
    operational_metrics: {
      latency_p50_ms: 0.005,
      latency_p95_ms: 0.482,
      estimated_cost_usd: 0.0362,
      fraud_loss_prevented_usd: 172320.45,
      fraud_loss_missed_usd: 0,
      legitimate_gmv_protected_usd: 10290,
      poisoning_attacks_caught: 4,
      poisoning_attacks_total: 4,
      coercion_interventions_saved: 4,
      kya_mandate_violations_blocked: 3,
      consortium_intercepts: 1,
      ipcw_drift: { psi: 0.0485, status: "STABLE" },
      tier3_llm_stats: {
        invocations: 152,
        total_events_seen: 2600,
        invocation_rate_pct: 5.85,
        live_api_calls: 0,
        fallback_calls: 152,
        active_provider: "deterministic_fallback",
      },
    },
    trace_walkthroughs: {
      "ATO-A-01": {
        decisions: [
          {
            event_id: 12,
            account_id: "ACCT-1001",
            action: "BLOCK",
            risk_score: 0.89,
            conformal_p_value: 0.0012,
            agent_id: "tx-detector",
            conversation_id: "conv_test_01",
            artifact_hash: "a".repeat(64),
            devils_advocate_verdict: "UPHOLD_BLOCK",
            reasoning:
              "[meko_collective] Transaction risk [ACCT-1001] $5377.70 country=RU: high amount $5377.70; untrusted device dev_atk_92 | recalled_live=4 recalled_patterns=2 vector_matches=0 -> BLOCK (score=0.89)",
            campaign_step: 1,
            is_payout: true,
          },
        ],
      },
      "APP-G-01": {
        decisions: [
          {
            event_id: 497,
            account_id: "ACCT-1039",
            action: "INTERVENE_COERCION",
            risk_score: 0.68,
            conformal_p_value: 0.004,
            coercion_detected: true,
            speedbump_prompt:
              "STOP: Are you on a phone call being asked to move money to a safe account?",
            challenge_outcome: "VICTIM_ABORTED_SCAM",
            agent_id: "tx-detector",
            reasoning: "Coerced customer transfer intercepted",
            campaign_step: 1,
          },
        ],
      },
    },
  },
  ring_graph: {
    "RING-01": {
      campaign_id: "RING-01",
      accounts: ["ACCT-1012", "ACCT-1013"],
      devices: ["dev_ring_01"],
      beneficiaries: ["MULE-RING-01"],
      edges: [
        { from: "ACCT-1012", to: "dev_ring_01", kind: "device", ts: "2026-11-10T01:00:00Z" },
        {
          from: "ACCT-1012",
          to: "MULE-RING-01",
          kind: "mule",
          amount: 4200,
          ts: "2026-11-10T02:00:00Z",
        },
      ],
    },
  },
};

describe("MEKOSUN V3 Supervisor Workbench", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/api/status")) {
        return new Response(JSON.stringify(MOCK_STATUS), { status: 200 });
      }
      if (url.includes("/api/adjudications")) {
        return new Response(
          JSON.stringify({ items: {}, summary: { total: 0, sealed: 0, cleared: 0 } }),
          { status: 200 }
        );
      }
      if (url.includes("/api/adjudicate")) {
        const parsed = init?.body ? JSON.parse(String(init.body)) : {};
        return new Response(
          JSON.stringify({
            status: "recorded",
            key: `${parsed.account_id}-${parsed.event_id}`,
            record: {
              key: `${parsed.account_id}-${parsed.event_id}`,
              event_id: parsed.event_id,
              account_id: parsed.account_id,
              disposition: parsed.disposition,
              is_fraud: parsed.disposition === "sealed",
              risk_score: parsed.risk_score ?? 0.68,
              conformal_p_value: 0.002,
              updated_at: "2026-11-29T10:00:00Z",
            },
            summary: { total: 1, sealed: 1, cleared: 0 },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/eval-report")) {
        return new Response(JSON.stringify(MOCK_REPORT), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });
  });

  it("renders parsed Kill-Chain Matrix without raw debug tokens, Copilot Speed-Bump preview, and Command Palette", async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/High-value wire transfer \(\$5,?377\.70\)/)).toBeInTheDocument();
    });
    // Ensure raw Python debug telemetry does not leak into timeline cards
    const matrixEl = document.getElementById("killChainMatrix")!;
    expect(within(matrixEl).queryByText(/vector_matches=0/)).not.toBeInTheDocument();
    expect(screen.getByText("★ Meko Early Block")).toBeInTheDocument();

    // Switch scenario to APP-G-01 and verify interactive Mobile Speed-Bump in Copilot
    fireEvent.click(screen.getAllByRole("button", { name: /APP-G-01/i })[0]!);
    await waitFor(() => {
      expect(
        screen.getByText(/Customer Cognitive Speed-Bump Issued/i)
      ).toBeInTheDocument();
    });
    expect(
      screen.getAllByText(/⏸ INTERVENE_COERCION 0.68/).length
    ).toBeGreaterThanOrEqual(2);

    // Test Copilot Widen panel, persisted Analyst Disposition sealing, Counterfactuals, FinCEN 5W1H, and parsed Trace Spans
    fireEvent.click(screen.getByRole("button", { name: /Widen forensics panel/i }));
    expect(document.querySelector(".replay-workbench.copilot-expanded")).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Seal & Approve Verdict/i }));
    await waitFor(() => {
      expect(screen.getByText(/SEALED · SAR READY/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText(/What-If Counterfactual Analysis/i));
    const checkboxes = document.querySelectorAll('.counterfactual-card input[type="checkbox"]');
    expect(checkboxes.length).toBeGreaterThanOrEqual(1);
    fireEvent.click(checkboxes[0]!);
    expect(screen.getByText(/Verdict Flipped/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Trace Spans/i }));
    const traceEl = document.getElementById("traceSpans")!;
    expect(within(traceEl).queryByText(/vector_matches=/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Cloud SAR/i }));
    expect(screen.getByText(/FinCEN 5W1H Narrative & Citations/i)).toBeInTheDocument();

    // Test Ring & Benchmarks Policy Simulator + Guided Tour
    fireEvent.click(screen.getByRole("tab", { name: /Ring & Benchmarks/i }));
    expect(screen.getByText(/Policy Threshold & Cost-Tradeoff Simulator/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Guided platform story tour/i }));
    expect(screen.getByText(/Slow-Burn ATO Early Catch/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Exit guided tour/i }));

    // Open Command Palette via button and verify options render, then close before switching tabs
    fireEvent.click(screen.getByRole("button", { name: /command palette/i }));
    expect(screen.getByText("Quick Jump Command Palette")).toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", { name: /Close command palette/i })
    );

    // Switch to V2 Frontier Lab workspace
    fireEvent.click(screen.getByRole("tab", { name: /APP & KYA Lab/i }));
    expect(screen.getByText("Hot Cache p50 / p95")).toBeInTheDocument();
    expect(screen.getByText("PSI 0.0485 · STABLE")).toBeInTheDocument();

    // Verify topbar sidebar toggle on desktop collapses the single sidebar without opening a duplicate drawer
    const origMatchMedia = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query === "(min-width: 1080px)",
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
    const desktopSidebar = document.getElementById("desktop-incident-sidebar")!;
    const mobileDrawer = document.getElementById("mobile-nav-drawer") as HTMLDialogElement;
    expect(desktopSidebar.hidden).toBe(false);
    expect(mobileDrawer.open).toBe(false);
    fireEvent.click(document.getElementById("drawer-open")!);
    expect(desktopSidebar.hidden).toBe(true);
    expect(mobileDrawer.open).toBe(false);
    fireEvent.click(document.getElementById("drawer-open")!);
    expect(desktopSidebar.hidden).toBe(false);
    window.matchMedia = origMatchMedia;
  });
});
