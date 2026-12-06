import { useEffect, useMemo, useState } from "react";
import { Pause, Play, RotateCcw } from "lucide-react";
import type { FraudRing } from "../../types/domain";
import { CopyChip } from "../ui/CopyChip";

interface FraudRingGraphProps {
  ring: FraudRing | undefined;
}

export function FraudRingGraph({ ring }: FraudRingGraphProps) {
  const [focusedNode, setFocusedNode] = useState<string | null>(null);
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);
  const [edgeCursor, setEdgeCursor] = useState<number>(999);
  const [isPlaying, setIsPlaying] = useState(false);

  const sortedEdges = useMemo(() => {
    if (!ring) return [];
    return [...ring.edges].sort((a, b) =>
      String(a.ts || "").localeCompare(String(b.ts || ""))
    );
  }, [ring]);

  const totalEdges = sortedEdges.length;
  const clampedCursor = Math.min(totalEdges, Math.max(1, edgeCursor));

  useEffect(() => {
    setFocusedNode(null);
    setIsPlaying(false);
    setEdgeCursor(totalEdges);
  }, [ring?.campaign_id, totalEdges]);

  useEffect(() => {
    if (!isPlaying || totalEdges === 0) return;
    const timer = window.setInterval(() => {
      setEdgeCursor((prev) => {
        if (prev >= totalEdges) {
          setIsPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, 650);
    return () => window.clearInterval(timer);
  }, [isPlaying, totalEdges]);

  if (!ring) {
    return <div className="sim-placeholder">No fraud-ring telemetry available.</div>;
  }

  const maxRows = Math.max(
    ring.accounts.length,
    ring.devices.length,
    ring.beneficiaries.length,
    2
  );
  const W = 920;
  const H = Math.max(280, maxRows * 64 + 66);

  const placeCol = (items: string[], x: number) =>
    items.map((id, idx) => {
      const span = H - 84;
      const step = items.length === 1 ? 0 : span / (items.length - 1);
      const y = items.length === 1 ? H / 2 + 8 : 54 + idx * step;
      return { id, x, y };
    });

  const acctNodes = placeCol(ring.accounts, 150);
  const devNodes = placeCol(ring.devices, 460);
  const benNodes = placeCol(ring.beneficiaries, 770);
  const pos: Record<string, { id: string; x: number; y: number }> = {};
  for (const n of [...acctNodes, ...devNodes, ...benNodes]) {
    pos[n.id] = n;
  }

  const visibleEdges = sortedEdges.slice(0, clampedCursor);
  const activeInspectNode = hoveredNode ?? focusedNode;
  const isEdgeActive = (from: string, to: string) =>
    !activeInspectNode || from === activeInspectNode || to === activeInspectNode;

  const hoverEntityStats = hoveredNode
    ? (() => {
        const role = ring.accounts.includes(hoveredNode)
          ? "Ring Account"
          : ring.devices.includes(hoveredNode)
            ? "Burner Device"
            : "Mule Beneficiary";
        const edges = sortedEdges.filter((e) => e.from === hoveredNode || e.to === hoveredNode);
        const outflow = edges.reduce(
          (sum, e) => sum + (e.kind === "mule" && e.amount ? Number(e.amount) : 0),
          0
        );
        const nPos = pos[hoveredNode];
        const leftPct = nPos ? (nPos.x / W) * 100 : 50;
        return { id: hoveredNode, role, edgeCount: edges.length, outflow, leftPct };
      })()
    : null;

  const renderNodes = (
    nodes: Array<{ id: string; x: number; y: number }>,
    strokeCol: string,
    colTitle: string,
    colX: number
  ) => (
    <g>
      <text
        x={colX}
        y={22}
        textAnchor="middle"
        fontSize={10.5}
        fontWeight={700}
        fill="var(--text-muted)"
      >
        {colTitle}
      </text>
      {nodes.map((n) => {
        const selected = focusedNode === n.id;
        return (
          <g
            key={n.id}
            tabIndex={0}
            role="button"
            aria-pressed={selected}
            aria-label={`Isolate ${colTitle} ${n.id}`}
            style={{ cursor: "pointer" }}
            onMouseEnter={() => setHoveredNode(n.id)}
            onMouseLeave={() => setHoveredNode(null)}
            onFocus={() => setHoveredNode(n.id)}
            onBlur={() => setHoveredNode(null)}
            onClick={() => setFocusedNode((prev) => (prev === n.id ? null : n.id))}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                setFocusedNode((prev) => (prev === n.id ? null : n.id));
              }
            }}
          >
            <rect
              className="ring-node-rect"
              x={n.x - 82}
              y={n.y - 17}
              width={164}
              height={34}
              rx={8}
              fill="var(--bg-surface)"
              stroke={strokeCol}
              strokeWidth={selected ? 2.8 : 1.8}
            />
            <text
              x={n.x}
              y={n.y + 4}
              textAnchor="middle"
              fontSize={11}
              fontWeight={selected ? 700 : 500}
              fontFamily="var(--font-mono)"
              fill="var(--text-primary)"
            >
              {n.id}
            </text>
          </g>
        );
      })}
    </g>
  );

  return (
    <>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "0.65rem",
          flexWrap: "wrap",
          marginBlockEnd: "0.65rem",
        }}
      >
        <button
          type="button"
          className="btn sm primary"
          onClick={() => {
            if (!isPlaying && clampedCursor >= totalEdges) {
              setEdgeCursor(1);
            }
            setIsPlaying((p) => !p);
          }}
        >
          {isPlaying ? (
            <>
              <Pause size={12} aria-hidden="true" /> Pause Ring
            </>
          ) : (
            <>
              <Play size={12} aria-hidden="true" /> Play Ring Assembly
            </>
          )}
        </button>
        <button
          type="button"
          className="btn sm"
          onClick={() => {
            setIsPlaying(false);
            setEdgeCursor(totalEdges);
          }}
        >
          <RotateCcw size={12} aria-hidden="true" /> Show All ({totalEdges})
        </button>
        <label htmlFor="ringEdgeScrubber" className="visually-hidden">
          Ring assembly step
        </label>
        <input
          id="ringEdgeScrubber"
          type="range"
          className="scrubber"
          min={1}
          max={Math.max(1, totalEdges)}
          value={clampedCursor}
          onChange={(e) => {
            setIsPlaying(false);
            setEdgeCursor(Number(e.target.value));
          }}
        />
        <span className="step-counter">
          Edge {clampedCursor} / {totalEdges}
        </span>
      </div>

      <div className="ring-svg-wrap" onMouseLeave={() => setHoveredNode(null)}>
        <svg
          id="ringGraphSvg"
          className="ring-svg"
          role="img"
          aria-label="Temporal motif graph showing ring accounts sharing burner devices and mule beneficiaries"
          viewBox={`0 0 ${W} ${H}`}
          style={{ height: `${Math.min(440, H)}px` }}
        >
          {visibleEdges.map((e, idx) => {
            const p1 = pos[e.from];
            const p2 = pos[e.to];
            if (!p1 || !p2) return null;
            const active = isEdgeActive(e.from, e.to);
            const col = e.kind === "device" ? "var(--violet)" : "var(--rose)";
            const x1 = p1.x + 82;
            const y1 = p1.y;
            const x2 = p2.x - 82;
            const y2 = p2.y;
            const cx = (x1 + x2) / 2;
            const midY = (y1 + y2) / 2;
            return (
              <g key={`${e.from}-${e.to}-${e.kind}-${idx}`}>
                <path
                  className="ring-edge"
                  d={`M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`}
                  fill="none"
                  stroke={col}
                  strokeWidth={active ? 2.3 : 1.2}
                  opacity={active ? 0.85 : 0.18}
                  strokeDasharray={e.kind === "device" ? "5 4" : undefined}
                />
                {e.kind === "mule" && e.amount != null && active && (
                  <text
                    x={(x1 + x2) * 0.56}
                    y={midY - 6}
                    textAnchor="middle"
                    fontSize={10}
                    fontWeight={700}
                    fontFamily="var(--font-mono)"
                    fill="var(--rose)"
                    paintOrder="stroke"
                    stroke="var(--bg-elevated)"
                    strokeWidth={4}
                    strokeLinejoin="round"
                  >
                    ${Number(e.amount).toLocaleString()}
                  </text>
                )}
              </g>
            );
          })}
          {renderNodes(acctNodes, "var(--accent)", "RING ACCOUNTS", 150)}
          {renderNodes(devNodes, "var(--violet)", "SHARED BURNER DEVICES", 460)}
          {renderNodes(benNodes, "var(--rose)", "MULE BENEFICIARIES", 770)}
        </svg>

        {hoverEntityStats && (
          <div
            className="viz-tooltip"
            role="status"
            style={{
              insetInlineStart: `${Math.max(12, Math.min(68, hoverEntityStats.leftPct))}%`,
              insetBlockStart: "0.5rem",
            }}
          >
            <div className="viz-tooltip-head">
              <span>{hoverEntityStats.role}</span>
              <span className="mono">{hoverEntityStats.id}</span>
            </div>
            <div className="viz-tooltip-row">
              <span>Connected Links</span>
              <strong className="mono">{hoverEntityStats.edgeCount}</strong>
            </div>
            {hoverEntityStats.outflow > 0 && (
              <div className="viz-tooltip-row">
                <span>Linked Outflow</span>
                <strong className="mono">
                  ${hoverEntityStats.outflow.toLocaleString()}
                </strong>
              </div>
            )}
          </div>
        )}
      </div>

      {(() => {
        const connectedEdges = focusedNode
          ? sortedEdges.filter(
              (e) => e.from === focusedNode || e.to === focusedNode
            )
          : sortedEdges;
        const muleFlow = connectedEdges.reduce(
          (sum, e) => sum + (e.kind === "mule" && e.amount ? Number(e.amount) : 0),
          0
        );
        return (
          <div className="ring-focus-strip" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              {focusedNode ? (
                <>
                  Focused Entity:
                  <CopyChip value={focusedNode} title="Copy entity ID" />
                  · {connectedEdges.length} connected edges · $
                  {muleFlow.toLocaleString()} linked outflow
                </>
              ) : (
                <>
                  Ring Topology Summary: {ring.accounts.length} compromised accounts ·{" "}
                  {ring.devices.length} burner devices · {sortedEdges.length} total links
                  (click any node to isolate)
                </>
              )}
            </span>
            {focusedNode && (
              <button
                type="button"
                className="btn sm"
                onClick={() => setFocusedNode(null)}
              >
                Clear Focus
              </button>
            )}
          </div>
        );
      })()}

      <div className="ev-chips" id="ringEntityChips" style={{ marginBlockStart: 10 }}>
        {ring.accounts.map((a) => (
          <button
            key={a}
            type="button"
            className="chip blue"
            style={{ border: 0, cursor: "pointer" }}
            onClick={() => setFocusedNode((prev) => (prev === a ? null : a))}
          >
            Account: {a}
          </button>
        ))}
        {ring.devices.map((d) => (
          <button
            key={d}
            type="button"
            className="chip violet"
            style={{ border: 0, cursor: "pointer" }}
            onClick={() => setFocusedNode((prev) => (prev === d ? null : d))}
          >
            Burner Device: {d}
          </button>
        ))}
        {ring.beneficiaries.map((b) => (
          <button
            key={b}
            type="button"
            className="chip red"
            style={{ border: 0, cursor: "pointer" }}
            onClick={() => setFocusedNode((prev) => (prev === b ? null : b))}
          >
            Mule: {b}
          </button>
        ))}
        {focusedNode && (
          <button
            type="button"
            className="chip"
            style={{ border: 0, cursor: "pointer" }}
            onClick={() => setFocusedNode(null)}
          >
            Clear filter ({focusedNode})
          </button>
        )}
      </div>
    </>
  );
}
