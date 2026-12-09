import { useState } from "react";
import {
  AlertTriangle,
  Check,
  ArrowUpRight,
  ShieldAlert,
  ChevronDown,
  RotateCcw,
} from "lucide-react";
import type { AttentionItem } from "../../types/operations";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { EmptyState } from "../ui/EmptyState";

interface AttentionQueueProps {
  items: AttentionItem[];
  onInspectEvent: (eventId: number) => void;
  onToggleAcknowledge: (checkId: number) => Promise<void>;
  acknowledgingId: number | null;
}

export function AttentionQueue({
  items,
  onInspectEvent,
  onToggleAcknowledge,
  acknowledgingId,
}: AttentionQueueProps) {
  const [showAcknowledged, setShowAcknowledged] = useState(false);
  const [expanded, setExpanded] = useState(true);

  const visibleItems = showAcknowledged
    ? items
    : items.filter((item) => !item.acknowledged);

  const openCount = items.filter((item) => !item.acknowledged).length;

  return (
    <section aria-labelledby="attention-heading" className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between border-b border-[#DCD9D0] pb-3">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="font-mono-num text-[11px] uppercase tracking-[0.12em] text-[#D76543]">
              Exceptions &amp; Triage
            </p>
            <div className="flex items-center gap-2.5">
              <h2
                id="attention-heading"
                className="font-editorial text-[24px] leading-7 font-medium text-[#242722]"
              >
                Requires Organiser Attention
              </h2>
              {openCount > 0 && (
                <Badge tone="burnt" mono dot>
                  {openCount} open
                </Badge>
              )}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2 self-start sm:self-auto">
          <div className="flex items-center gap-1 bg-[#ECE9E0] p-1 rounded-[8px] border border-[#DCD9D0]">
            <button
              type="button"
              onClick={() => setShowAcknowledged(false)}
              className={`px-2.5 py-1 text-xs font-medium rounded-[6px] transition-all cursor-pointer ${
                !showAcknowledged
                  ? "bg-[#FAF9F5] text-[#242722] shadow-xs"
                  : "text-[#53574F] hover:text-[#242722]"
              }`}
            >
              Open ({openCount})
            </button>
            <button
              type="button"
              onClick={() => setShowAcknowledged(true)}
              className={`px-2.5 py-1 text-xs font-medium rounded-[6px] transition-all cursor-pointer ${
                showAcknowledged
                  ? "bg-[#FAF9F5] text-[#242722] shadow-xs"
                  : "text-[#53574F] hover:text-[#242722]"
              }`}
            >
              All ({items.length})
            </button>
          </div>

          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            aria-expanded={expanded}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-[#53574F] hover:text-[#242722] bg-[#FAF9F5] border border-[#DCD9D0] rounded-[7px] cursor-pointer transition-colors"
          >
            <span>{expanded ? "Collapse" : "Expand"}</span>
            <ChevronDown
              className={`w-3.5 h-3.5 transition-transform duration-200 ${
                expanded ? "rotate-180" : ""
              }`}
            />
          </button>
        </div>
      </div>

      <div className="collapsible-grid" data-open={expanded} aria-hidden={!expanded}>
        <div
          className={`collapsible-inner ${
            expanded ? "" : "invisible pointer-events-none"
          }`}
        >
          {visibleItems.length === 0 ? (
            <EmptyState
              title="No unacknowledged exceptions"
              description="All deterministic rule checks and risk alerts in this queue have been reviewed."
            />
          ) : (
            <div className="surface-card divide-y divide-[#DCD9D0] overflow-hidden">
              {visibleItems.map((item) => {
                const isCritical = item.severity === "critical";
                const isBusy = acknowledgingId === item.id;

                return (
                  <article
                    key={item.id}
                    className={`relative p-4 sm:px-5 sm:py-4 transition-all duration-200 ${
                      item.acknowledged
                        ? "opacity-65 bg-[#F4F2EC]/70"
                        : "bg-[#FAF9F5] hover:bg-[#ECE9E0]/35"
                    }`}
                  >
                    <div
                      aria-hidden="true"
                      className={`absolute left-0 top-0 bottom-0 w-[3px] transition-colors ${
                        item.acknowledged
                          ? "bg-[#C9C5BA]"
                          : isCritical
                            ? "bg-[#D76543]"
                            : "bg-[#A97126]"
                      }`}
                    />

                    <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                      <div className="space-y-1.5 pl-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge tone={isCritical ? "burnt" : "ochre"} mono>
                            {isCritical ? (
                              <ShieldAlert className="w-3 h-3" />
                            ) : (
                              <AlertTriangle className="w-3 h-3" />
                            )}
                            {item.severity.toUpperCase()}
                          </Badge>
                          <Badge tone="neutral" mono>
                            {item.rule_code}
                          </Badge>
                          <button
                            type="button"
                            onClick={() => onInspectEvent(item.event_id)}
                            className="inline-flex items-center gap-1 font-mono-num text-[11px] font-medium text-[#242722] underline decoration-[#C9C5BA] underline-offset-2 hover:decoration-[#242722] cursor-pointer"
                          >
                            {item.event_code} · {item.event_name}
                            <ArrowUpRight className="w-3 h-3" />
                          </button>
                        </div>

                        <h3 className="text-[15px] font-semibold text-[#242722] leading-snug">
                          {item.title}
                        </h3>

                        <p className="text-[13px] text-[#53574F] leading-relaxed max-w-3xl">
                          {item.explanation}
                        </p>

                        {item.suggested_correction && (
                          <div className="mt-2 pt-2 border-t border-dashed border-[#DCD9D0] text-[12px] text-[#242722]">
                            <span className="font-mono-num uppercase tracking-wider text-[10px] text-[#787C73] mr-2">
                              Recommended Action
                            </span>
                            {item.suggested_correction}
                          </div>
                        )}
                      </div>

                      <div className="flex items-center gap-2 pl-1.5 lg:pl-0 shrink-0">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => onInspectEvent(item.event_id)}
                        >
                          Inspect Event
                        </Button>
                        <Button
                          size="sm"
                          variant={item.acknowledged ? "ghost" : "primary"}
                          disabled={isBusy}
                          onClick={() => onToggleAcknowledge(item.id)}
                        >
                          {item.acknowledged ? (
                            <RotateCcw className="w-3.5 h-3.5" />
                          ) : (
                            <Check className="w-3.5 h-3.5" />
                          )}
                          {isBusy
                            ? "Saving..."
                            : item.acknowledged
                              ? "Reopen"
                              : "Acknowledge"}
                        </Button>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
