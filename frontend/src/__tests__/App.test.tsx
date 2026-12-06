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
            cited_kb_policies: [
              {
                policy_id: "Playbook §1",
                section: "Decision Thresholds & Two-Speed Hot/Warm SLA Policy",
                excerpt: "BLOCK at >= 0.72; emits SAR artifact and queues for human adjudication.",
                source: "meko_cloud_kb",
                rerank_score: 0.98,
              },
            ],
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
    window.localStorage?.clear?.();
    window.history.replaceState(null, "", "/");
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
      if (url.includes("/api/redteam/poison")) {
        return new Response(
          JSON.stringify({
            live_meko: false,
            provenance: {
              taint_label: "INJECTION_SUSPECT",
              auth_assurance_level: "AAL1",
              valid_until: "2026-12-06T12:00:00Z",
              provenance_hmac: "hmac_test_abcdef1234567890",
            },
            step1_ticket: {
              event_id: 901,
              account_id: "ACCT-1033",
              action: "STEP_UP",
              risk_score: 0.62,
              agent_id: "support-detector",
              reasoning: "Untrusted concierge claim | poisoning=True -> STEP_UP (score=0.62)",
              campaign_step: 1,
            },
            step2_transaction: {
              event_id: 902,
              account_id: "ACCT-1033",
              action: "BLOCK",
              risk_score: 0.88,
              agent_id: "tx-detector",
              poisoning_detected: true,
              devils_advocate_verdict: "UPHOLD_BLOCK",
              reasoning: "Blocked wire despite ticket claim | poisoning=True -> BLOCK (score=0.88)",
              campaign_step: 2,
            },
          }),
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
            summary: {
              total: parsed.disposition === "open" ? 0 : 1,
              sealed: parsed.disposition === "sealed" ? 1 : 0,
              cleared: parsed.disposition === "cleared" ? 1 : 0,
            },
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
    expect(screen.getByRole("button", { name: /Stream Agents/i })).toBeInTheDocument();
    expect(screen.getAllByText("MEKOSUN MCP Server").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Grounded Policy Citations/i)).toBeInTheDocument();
    expect(screen.getByText(/Meko Cloud KB \(0.98\)/i)).toBeInTheDocument();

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

  it("supports floating Undo toast, sidebar triage progress, kill-chain filters, Focus Mode, 1-click presets, and 5-beat tour", async () => {
    render(<App />);

    const desktopSidebar = document.getElementById("desktop-incident-sidebar")!;
    await waitFor(() => {
      expect(within(desktopSidebar).getByText(/0\/2 triaged/i)).toBeInTheDocument();
    });

    // Seal active event and verify Undo toast + sidebar triage update + Score Attribution card
    expect(screen.getByText(/Score Attribution & Memory Diff/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Seal & Approve Verdict/i }));
    await waitFor(() => {
      expect(within(desktopSidebar).getByText(/1\/2 triaged/i)).toBeInTheDocument();
    });
    expect(within(desktopSidebar).getByText(/✓ Sealed/)).toBeInTheDocument();
    const undoBtn = screen.getByRole("button", { name: "Undo" });
    fireEvent.click(undoBtn);
    await waitFor(() => {
      expect(within(desktopSidebar).getByText(/0\/2 triaged/i)).toBeInTheDocument();
    });

    // Kill-chain Meko Wins filter preserves exact step selection
    fireEvent.click(screen.getByRole("button", { name: /Meko Wins \(1\)/i }));
    expect(document.querySelectorAll("#killChainMatrix .kill-row")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: /^All \(1\)/i }));

    // Focus Mode hides KPI strip and collapses desktop sidebar, then restores cleanly
    fireEvent.click(screen.getByRole("button", { name: /Toggle focus mode/i }));
    expect(screen.getByText(/Focus Mode Active/i)).toBeInTheDocument();
    expect(desktopSidebar.hidden).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: /Exit Focus Mode/i }));
    expect(desktopSidebar.hidden).toBe(false);

    // Guided Tour reaches beat 5/5 (Self-Learning)
    fireEvent.click(screen.getByRole("button", { name: /Guided platform story tour/i }));
    fireEvent.click(screen.getByRole("button", { name: /Jump to tour step 5/i }));
    expect(screen.getByText(/5\/5 · Closed-Loop Self-Learning/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Exit guided tour/i }));

    // 1-click preset on MemoryFirewallView auto-runs /api/redteam/poison and handles failure with Retry
    fireEvent.click(screen.getByRole("tab", { name: /Firewall Sandbox/i }));
    fireEvent.click(screen.getByRole("button", { name: /Zero-Keyword Concierge Framing/i }));
    await waitFor(() => {
      expect(screen.getByText(/Control Plane \(SYSTEM_VERIFIED\)/i)).toBeInTheDocument();
    });

    const prevFetch = globalThis.fetch;
    vi.spyOn(globalThis, "fetch").mockImplementationOnce(async () => {
      throw new Error("Simulated backend timeout");
    });
    fireEvent.submit(document.getElementById("poisonForm")!);
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/Simulated backend timeout/i);
    });
    expect(screen.getByRole("button", { name: /Retry/i })).toBeInTheDocument();
    globalThis.fetch = prevFetch;
  });

  it("initializes directly onto deep-linked workspace tab via URL search params", async () => {
    window.history.replaceState(null, "", "/?tab=intelligence");
    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("tab", { name: /Ring & Benchmarks/i })).toHaveAttribute(
        "aria-selected",
        "true"
      );
    });
    expect(screen.getByText(/Policy Threshold & Cost-Tradeoff Simulator/i)).toBeInTheDocument();
  });

  it("supports Executive vs Forensic density mode, Next Catch jump, live provenance strip, Benchmark CSV export, and Tour beat 2 live probe", async () => {
    render(<App />);

    const desktopSidebar = document.getElementById("desktop-incident-sidebar")!;
    await waitFor(() => {
      expect(within(desktopSidebar).getByText("Meko Cloud")).toBeInTheDocument();
    });
    expect(within(desktopSidebar).getByText("JSONL Snapshot")).toBeInTheDocument();

    // Next Catch button exists and navigates cleanly
    const nextCatchBtn = document.getElementById("jumpDivergenceBtn")!;
    expect(nextCatchBtn).toBeInTheDocument();
    fireEvent.click(nextCatchBtn);

    // Executive vs Forensic view mode switch
    expect(document.querySelector(".sensor-grid")).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Executive$/i }));
    expect(screen.getByText(/Executive Verdict Summary/i)).toBeInTheDocument();
    expect(document.querySelector(".sensor-grid")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Forensic$/i }));
    expect(document.querySelector(".sensor-grid")).not.toBeNull();

    // Ring & Benchmarks Export CSV button
    fireEvent.click(screen.getByRole("tab", { name: /Ring & Benchmarks/i }));
    expect(screen.getByRole("button", { name: /Export CSV/i })).toBeInTheDocument();

    // Guided Tour Beat 2 triggers live POISON-E-03 probe automatically
    fireEvent.click(screen.getByRole("button", { name: /Guided platform story tour/i }));
    fireEvent.click(screen.getByRole("button", { name: /Jump to tour step 2/i }));
    fireEvent.click(screen.getByRole("button", { name: /Run POISON-E-03 Probe/i }));
    await waitFor(() => {
      expect(screen.getByText(/Control Plane \(SYSTEM_VERIFIED\)/i)).toBeInTheDocument();
    });
  });

  it("renders KPI sparklines, chart keyboard tooltip, empty-state CTAs, and Welcome 60s auto-demo", async () => {
    render(<App />);

    await waitFor(() => {
      expect(document.querySelectorAll(".kpi-sparkline").length).toBe(6);
    });

    // RiskTrajectoryChart SVG step nodes are keyboard focusable and open .viz-tooltip
    const stepButton = document.querySelector('#riskChart circle[role="button"]');
    expect(stepButton).not.toBeNull();
    fireEvent.focus(stepButton!);
    await waitFor(() => {
      const tooltip = document.querySelector(".chart-box .viz-tooltip");
      expect(tooltip).not.toBeNull();
    });
    fireEvent.blur(stepButton!);

    // Firewall Sandbox empty state CTA executes probe directly
    fireEvent.click(screen.getByRole("tab", { name: /Firewall Sandbox/i }));
    const poisonEmptyBtn = screen.getByRole("button", {
      name: /Run POISON-E-03 Concierge Framing/i,
    });
    expect(poisonEmptyBtn.closest(".empty-state-card")).not.toBeNull();
    fireEvent.click(poisonEmptyBtn);
    await waitFor(() => {
      expect(screen.getByText(/Control Plane \(SYSTEM_VERIFIED\)/i)).toBeInTheDocument();
    });

    // APP & KYA Lab empty states render clean 1-click CTAs
    fireEvent.click(screen.getByRole("tab", { name: /APP & KYA Lab/i }));
    expect(screen.getByRole("button", { name: /Run Mule Relay \(\$4,650\)/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Run DOM Gift-Card Hijack/i })).toBeInTheDocument();

    // Command Palette opens WelcomeModal and starts 60s Auto-Play Demo
    fireEvent.click(screen.getByRole("button", { name: /command palette/i }));
    fireEvent.click(screen.getByText(/Open Welcome & Quick-Start Guide/i));
    const startAutoBtn = screen.getByRole("button", { name: /Start 60s Auto-Play Demo/i });
    expect(startAutoBtn).toBeInTheDocument();
    fireEvent.click(startAutoBtn);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Pause Demo \(0s \/ 60s\)/i })).toBeInTheDocument();
    });
    expect(document.querySelector(".auto-demo-progress")).not.toBeNull();
  });
});
