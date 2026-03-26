import { useEffect, useMemo, useState } from "react";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

function Button({ children, onClick, disabled }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{
        background: disabled ? "#1f2a44" : "#2f81f7",
        border: "1px solid #1f2a44",
        color: "white",
        padding: "10px 12px",
        borderRadius: 10,
        cursor: disabled ? "not-allowed" : "pointer",
        fontWeight: 600
      }}
    >
      {children}
    </button>
  );
}

function Pill({ children, tone = "neutral" }) {
  const colors = useMemo(() => {
    if (tone === "good") return { bg: "#0a3d1f", fg: "#7ee787", bd: "#1f6f3a" };
    if (tone === "bad") return { bg: "#3d0a12", fg: "#ffa198", bd: "#7a1b2a" };
    return { bg: "#111a2d", fg: "#c9d1d9", bd: "#27324b" };
  }, [tone]);
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 8,
        padding: "4px 10px",
        borderRadius: 999,
        border: `1px solid ${colors.bd}`,
        background: colors.bg,
        color: colors.fg,
        fontSize: 12,
        fontWeight: 600
      }}
    >
      {children}
    </span>
  );
}

async function api(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return await res.json();
}

export default function App() {
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const refresh = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api("/leads");
      setLeads(data);
    } catch (e) {
      setError(String(e.message ?? e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  const trigger = async (path) => {
    setBusy(true);
    setError("");
    try {
      const triggerResp = await api(path, { method: "POST", body: JSON.stringify({}) });
      const taskId = triggerResp?.task_id;
      if (!taskId) throw new Error("No task_id returned by backend.");

      // Wait for background task to finish before refreshing UI.
      const maxWaitMs = 90_000;
      const pollEveryMs = 1500;
      const start = Date.now();

      // eslint-disable-next-line no-constant-condition
      while (true) {
        const status = await api(`/tasks/${taskId}`);
        if (status.state === "SUCCESS" || status.state === "FAILURE") {
          await refresh();
          if (status.state === "FAILURE" && status.error) setError(status.error);
          break;
        }

        if (Date.now() - start > maxWaitMs) {
          await refresh();
          setError("Task took too long; UI refreshed with latest DB state.");
          break;
        }

        await sleep(pollEveryMs);
      }
    } catch (e) {
      setError(String(e.message ?? e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ maxWidth: 1100, margin: "0 auto", padding: 24 }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 16 }}>
        <div>
          <div style={{ fontSize: 22, fontWeight: 800 }}>Bark Lead Agent (PoC)</div>
          <div style={{ color: "#9da7b3", marginTop: 6 }}>
            Scrape → Score → Generate proposals → Store in Postgres
          </div>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <Button onClick={() => trigger("/scrape-leads")} disabled={busy}>
            Scrape Leads
          </Button>
          <Button onClick={() => trigger("/process-leads")} disabled={busy}>
            Process Leads
          </Button>
          <Button onClick={refresh} disabled={loading}>
            Refresh
          </Button>
        </div>
      </div>

      {error ? (
        <div
          style={{
            marginTop: 16,
            padding: 12,
            background: "#2a0f14",
            border: "1px solid #7a1b2a",
            borderRadius: 12,
            color: "#ffa198"
          }}
        >
          {error}
        </div>
      ) : null}

      <div style={{ marginTop: 18, display: "flex", alignItems: "center", gap: 10 }}>
        <Pill>{loading ? "Loading…" : `${leads.length} leads`}</Pill>
        <Pill tone="good">score &gt; 0.8 ⇒ proposal</Pill>
      </div>

      <div style={{ marginTop: 18, display: "grid", gridTemplateColumns: "repeat(1, minmax(0, 1fr))", gap: 14 }}>
        {leads.map((l) => {
          const tone = l.score == null ? "neutral" : l.score > 0.8 ? "good" : l.score < 0.4 ? "bad" : "neutral";
          return (
            <div
              key={l.id}
              style={{
                background: "#0f172a",
                border: "1px solid #22304f",
                borderRadius: 14,
                padding: 16
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", gap: 12, alignItems: "flex-start" }}>
                <div style={{ fontSize: 16, fontWeight: 800, lineHeight: 1.25 }}>{l.title}</div>
                <Pill tone={tone}>{l.score == null ? "unscored" : `score: ${l.score.toFixed(2)}`}</Pill>
              </div>
              <div style={{ color: "#9da7b3", marginTop: 8, display: "flex", gap: 10, flexWrap: "wrap" }}>
                {l.budget ? <Pill>{l.budget}</Pill> : null}
                {l.location ? <Pill>{l.location}</Pill> : null}
              </div>
              {l.description ? (
                <div style={{ marginTop: 10, color: "#c9d1d9", whiteSpace: "pre-wrap" }}>{l.description}</div>
              ) : null}
              {l.score_reason ? (
                <div style={{ marginTop: 10, color: "#9da7b3" }}>
                  <span style={{ fontWeight: 700 }}>Reason: </span>
                  {l.score_reason}
                </div>
              ) : null}
              {l.proposal_text ? (
                <div
                  style={{
                    marginTop: 12,
                    background: "#0b1220",
                    border: "1px solid #22304f",
                    borderRadius: 12,
                    padding: 12,
                    whiteSpace: "pre-wrap"
                  }}
                >
                  {l.proposal_text}
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
    </div>
  );
}

