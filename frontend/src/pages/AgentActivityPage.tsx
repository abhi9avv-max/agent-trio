import { useEffect, useState } from "react";
import { Activity, ArrowUpRight, RefreshCw } from "lucide-react";
import type { AgentActivityItem, EventSummary } from "../types/operations";
import { fetchAllActivity } from "../lib/api";
import { formatRelativeTimestamp } from "../lib/format";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { EmptyState } from "../components/ui/EmptyState";

interface AgentActivityPageProps {
  events: EventSummary[];
  onOpenEventWorkspace: (eventId: number) => void;
}

const agentTone: Record<string, "ink" | "olive" | "burnt"> = {
  Mastermind: "ink",
  Workhorse: "olive",
  "Devil's Advocate": "burnt",
};

export function AgentActivityPage({
  events,
  onOpenEventWorkspace,
}: AgentActivityPageProps) {
  const [selectedEventId, setSelectedEventId] = useState<string>("all");
  const [selectedAgent, setSelectedAgent] = useState<string>("all");
  const [items, setItems] = useState<AgentActivityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadLogs() {
    setLoading(true);
    setError(null);
    try {
      const eventId = selectedEventId === "all" ? undefined : Number(selectedEventId);
      const agent = selectedAgent === "all" ? undefined : selectedAgent;
      const rows = await fetchAllActivity(eventId, agent);
      setItems(rows);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load activity log.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadLogs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedEventId, selectedAgent]);

  return (
    <div className="animate-panel space-y-6">
      <header className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between border-b border-[#DCD9D0] pb-5">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.14em] text-[#62665E]">
            Audit Trail · Persisted SQLite Logs
          </p>
          <h1 className="font-editorial text-[34px] leading-[1.08] font-normal text-[#242722] mt-1">
            Agent Activity Feed
          </h1>
          <p className="text-[14px] text-[#4D5149] mt-1.5 max-w-2xl">
            Chronological log of actual backend decisions, Mastermind plan proposals,
            Workhorse updates, and Devil&apos;s Advocate verification checks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by event"
            value={selectedEventId}
            onChange={(e) => setSelectedEventId(e.target.value)}
            className="h-9 px-3 text-xs bg-[#FAF9F5] border border-[#DCD9D0] rounded-[7px] text-[#242722]"
          >
            <option value="all">All Events</option>
            {events.map((ev) => (
              <option key={ev.id} value={ev.id}>
                {ev.code} · {ev.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by agent"
            value={selectedAgent}
            onChange={(e) => setSelectedAgent(e.target.value)}
            className="h-9 px-3 text-xs bg-[#FAF9F5] border border-[#DCD9D0] rounded-[7px] text-[#242722]"
          >
            <option value="all">All Agents</option>
            <option value="Mastermind">Mastermind</option>
            <option value="Workhorse">Workhorse</option>
            <option value="Devil's Advocate">Devil&apos;s Advocate</option>
          </select>

          <Button size="sm" variant="secondary" onClick={loadLogs} disabled={loading}>
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </header>

      {error && (
        <div className="border border-[#D76543] bg-[#F7E8E3] rounded-[8px] p-4 text-sm text-[#242722]">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-3">
          <div className="h-20 rounded-[8px] skeleton-shimmer" />
          <div className="h-20 rounded-[8px] skeleton-shimmer" />
          <div className="h-20 rounded-[8px] skeleton-shimmer" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No recorded activity for this filter"
          description="Generate a Mastermind plan, run verification, or simulate a change impact to record backend agent events."
        />
      ) : (
        <div className="surface-card divide-y divide-[#DCD9D0] overflow-hidden">
          {items.map((entry) => (
            <div
              key={entry.id}
              className="p-4 sm:px-5 flex flex-col sm:flex-row sm:items-start justify-between gap-3 hover:bg-[#ECE9E0]/30 transition-colors"
            >
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={agentTone[entry.agent_name] ?? "neutral"} dot>
                    <Activity className="w-3 h-3" />
                    {entry.agent_name}
                  </Badge>
                  <button
                    type="button"
                    onClick={() => onOpenEventWorkspace(entry.event_id)}
                    className="inline-flex items-center gap-1 font-mono-num text-xs font-medium text-[#242722] underline decoration-[#C9C5BA] underline-offset-2 hover:decoration-[#D76543] cursor-pointer"
                  >
                    {entry.event_code}
                    <ArrowUpRight className="w-3 h-3" />
                  </button>
                  <span className="font-mono-num text-[11px] text-[#62665E]">
                    #{entry.id}
                  </span>
                </div>

                <p className="text-[14px] font-medium text-[#242722]">
                  {entry.action_summary}
                </p>
                {entry.detail && (
                  <p className="text-[12px] text-[#4D5149]">{entry.detail}</p>
                )}
              </div>

              <div className="font-mono-num text-[11px] text-[#62665E] shrink-0">
                {entry.created_at.slice(0, 10)} · {formatRelativeTimestamp(entry.created_at)}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
