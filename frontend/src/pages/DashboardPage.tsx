import type { CSSProperties } from "react";
import type { DashboardResponse } from "../types/operations";
import { MetricStrip } from "../components/dashboard/MetricStrip";
import { AttentionQueue } from "../components/dashboard/AttentionQueue";
import { ActiveEventsLedger } from "../components/dashboard/ActiveEventsLedger";
import { MilestoneSchedule } from "../components/dashboard/MilestoneSchedule";
import { AgentStatusStrip } from "../components/dashboard/AgentStatusStrip";
import { Badge } from "../components/ui/Badge";

interface DashboardPageProps {
  data: DashboardResponse;
  onInspectEvent: (eventId: number) => void;
  onToggleAcknowledge: (checkId: number) => Promise<void>;
  acknowledgingId: number | null;
}

const staggerStyle = (index: number): CSSProperties =>
  ({ "--stagger": index } as CSSProperties);

export function DashboardPage({
  data,
  onInspectEvent,
  onToggleAcknowledge,
  acknowledgingId,
}: DashboardPageProps) {
  return (
    <div className="space-y-9">
      {/* Editorial Hero Header */}
      <header
        className="animate-stagger flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between"
        style={staggerStyle(0)}
      >
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-2">
            <span className="font-mono-num text-[11px] uppercase tracking-[0.14em] text-[#787C73]">
              Operational Briefing
            </span>
            <span className="text-[#C9C5BA]">/</span>
            <span className="font-mono-num text-[11px] text-[#53574F]">
              {data.system.database_engine}
            </span>
          </div>
          <h1 className="font-editorial text-[34px] sm:text-[40px] leading-[1.08] font-normal text-[#242722]">
            Campus Production Overview
          </h1>
          <p className="text-[14px] text-[#53574F] mt-2 max-w-2xl leading-relaxed">
            Real-time budget ceilings, verification blockers, and upcoming run-of-show
            milestones across active student productions.
          </p>
        </div>

        {data.system.demo_mode && (
          <div className="border border-[#E5D0B1] bg-[#F6EDE0]/80 rounded-[9px] px-4 py-3 max-w-md shadow-2xs">
            <div className="flex items-center gap-2">
              <Badge tone="ochre" mono dot>
                DEMO MODE ACTIVE
              </Badge>
              <span className="text-xs font-medium text-[#242722]">
                {data.system.provider_label}
              </span>
            </div>
            <p className="text-[11px] text-[#53574F] mt-1.5 leading-snug">
              Persisting records locally in SQLite with demo seed events. Set{" "}
              <code className="font-mono-num">GEMINI_API_KEY</code> in{" "}
              <code className="font-mono-num">.env</code> to enable live Gemini planning.
            </p>
          </div>
        )}
      </header>

      {/* Horizontal Ruled KPI Ledger */}
      <div className="animate-stagger" style={staggerStyle(1)}>
        <MetricStrip metrics={data.metrics} />
      </div>

      {/* Prioritised Exceptions First */}
      <div className="animate-stagger" style={staggerStyle(2)}>
        <AttentionQueue
          items={data.attention_queue}
          onInspectEvent={onInspectEvent}
          onToggleAcknowledge={onToggleAcknowledge}
          acknowledgingId={acknowledgingId}
        />
      </div>

      {/* Active Events Production Table */}
      <div className="animate-stagger" style={staggerStyle(3)}>
        <ActiveEventsLedger events={data.events} onInspectEvent={onInspectEvent} />
      </div>

      {/* Split Horizon: Upcoming Milestones & Agent Trio Audit Feed */}
      <div
        className="animate-stagger grid grid-cols-1 xl:grid-cols-12 gap-8 items-start"
        style={staggerStyle(4)}
      >
        <div className="xl:col-span-7">
          <MilestoneSchedule
            milestones={data.upcoming_milestones}
            onInspectEvent={onInspectEvent}
          />
        </div>
        <div className="xl:col-span-5">
          <AgentStatusStrip
            system={data.system}
            activities={data.recent_agent_activity}
            onInspectEvent={onInspectEvent}
          />
        </div>
      </div>
    </div>
  );
}
