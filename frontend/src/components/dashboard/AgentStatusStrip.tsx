import type { AgentActivityItem, SystemStatus } from "../../types/operations";
import { formatRelativeTimestamp } from "../../lib/format";
import { Badge } from "../ui/Badge";

interface AgentStatusStripProps {
  system: SystemStatus;
  activities: AgentActivityItem[];
  onInspectEvent: (eventId: number) => void;
}

const agentBadgeTone: Record<string, "ink" | "olive" | "burnt"> = {
  Mastermind: "ink",
  Workhorse: "olive",
  "Devil's Advocate": "burnt",
};

export function AgentStatusStrip({
  system,
  activities,
  onInspectEvent,
}: AgentStatusStripProps) {
  return (
    <section aria-labelledby="agent-feed-heading" className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between border-b border-[#DCD9D0] pb-3">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.12em] text-[#787C73]">
            Audit Trail
          </p>
          <h2
            id="agent-feed-heading"
            className="font-editorial text-[22px] leading-7 font-medium text-[#242722]"
          >
            Recent Trio Activity
          </h2>
        </div>

        <Badge tone={system.demo_mode ? "ochre" : "olive"} mono dot>
          {system.provider_label}
        </Badge>
      </div>

      <div className="surface-card divide-y divide-[#DCD9D0] overflow-hidden">
        {activities.map((entry) => (
          <div
            key={entry.id}
            className="p-3.5 sm:px-4 hover:bg-[#ECE9E0]/35 transition-colors"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge tone={agentBadgeTone[entry.agent_name] ?? "neutral"}>
                  {entry.agent_name}
                </Badge>
                <button
                  type="button"
                  onClick={() => onInspectEvent(entry.event_id)}
                  className="font-mono-num text-[11px] text-[#53574F] hover:text-[#D76543] underline decoration-[#C9C5BA] underline-offset-2 transition-colors cursor-pointer"
                >
                  {entry.event_code}
                </button>
              </div>
              <span className="font-mono-num text-[11px] text-[#787C73]">
                {formatRelativeTimestamp(entry.created_at)}
              </span>
            </div>

            <p className="text-[13px] font-medium text-[#242722] mt-1.5 leading-snug">
              {entry.action_summary}
            </p>
            {entry.detail && (
              <p className="text-[12px] text-[#53574F] mt-0.5 leading-snug">
                {entry.detail}
              </p>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
