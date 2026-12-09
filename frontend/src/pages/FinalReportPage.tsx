import { useEffect, useState } from "react";
import { Printer, ShieldCheck, ShieldX, Clock3 } from "lucide-react";
import type { EventDetail, EventSummary } from "../types/operations";
import { fetchEventDetail } from "../lib/api";
import { formatINR, formatShortDate } from "../lib/format";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { EmptyState } from "../components/ui/EmptyState";

interface FinalReportPageProps {
  events: EventSummary[];
  onOpenEventWorkspace: (eventId: number) => void;
}

export function FinalReportPage({
  events,
  onOpenEventWorkspace,
}: FinalReportPageProps) {
  const [selectedEventId, setSelectedEventId] = useState<number>(events[0]?.id ?? 0);
  const [detail, setDetail] = useState<EventDetail | null>(null);
  const [loading, setLoading] = useState(true);

  const activeEvent = events.find((e) => e.id === selectedEventId) ?? events[0];

  useEffect(() => {
    if (!activeEvent) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    fetchEventDetail(activeEvent.id)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeEvent?.id]);

  if (!activeEvent) {
    return (
      <EmptyState
        title="No events to report"
        description="Create and manage an event first to generate its final production report."
      />
    );
  }

  const totalPlanned = detail
    ? detail.budget_items.reduce((s, b) => s + b.planned_amount, 0)
    : 0;
  const totalActual = detail
    ? detail.budget_items.reduce((s, b) => s + b.actual_amount, 0)
    : 0;
  const variance = (detail?.summary.allocated_budget ?? 0) - totalActual;
  const completedTasks = detail
    ? detail.tasks.filter((t) => t.status === "completed").length
    : 0;
  const taskPct =
    detail && detail.tasks.length > 0
      ? Math.round((completedTasks / detail.tasks.length) * 100)
      : 0;
  const completedChecklist = detail
    ? detail.checklist_items.filter((c) => c.is_completed).length
    : 0;

  // Deterministic lessons learned derived strictly from actual DB metrics
  const lessons: string[] = [];
  if (detail) {
    if (totalActual > detail.summary.allocated_budget) {
      lessons.push(
        `Actual expenditure exceeded approved ceiling by ${formatINR(
          totalActual - detail.summary.allocated_budget
        )}; enforce earlier vendor quote lock-ins.`
      );
    } else if (detail.budget_items.length > 0) {
      lessons.push(
        `Expenditure remained within approved ceiling with ${formatINR(
          variance
        )} unspent margin.`
      );
    }
    const blockedCount = detail.tasks.filter((t) => t.status === "blocked").length;
    if (blockedCount > 0) {
      lessons.push(
        `${blockedCount} task(s) remain blocked and require escalation before event closeout.`
      );
    }
    if (detail.summary.verification_status === "failed") {
      lessons.push(
        "Event failed Devil's Advocate verification; resolve critical capacity/budget/schedule violations before sign-off."
      );
    } else if (detail.summary.verification_status === "verified") {
      lessons.push(
        "All deterministic verification rules passed prior to production sign-off."
      );
    }
  }

  return (
    <div className="animate-panel space-y-7">
      <header className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between border-b border-[#DCD9D0] pb-5">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.14em] text-[#62665E]">
            Production Closeout · Executive Dossier
          </p>
          <h1 className="font-editorial text-[34px] leading-[1.08] font-normal text-[#242722] mt-1">
            Final Event Report
          </h1>
          <p className="text-[14px] text-[#4D5149] mt-1.5">
            Consolidated budget variance, task completion, verification gate status, and lessons learned.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 print:hidden">
          <select
            aria-label="Select event for final report"
            value={activeEvent.id}
            onChange={(e) => setSelectedEventId(Number(e.target.value))}
            className="h-9 px-3 text-xs bg-[#FAF9F5] border border-[#DCD9D0] rounded-[7px] text-[#242722]"
          >
            {events.map((ev) => (
              <option key={ev.id} value={ev.id}>
                {ev.code} · {ev.name}
              </option>
            ))}
          </select>

          <Button
            size="sm"
            variant="secondary"
            onClick={() => onOpenEventWorkspace(activeEvent.id)}
          >
            Open Workspace
          </Button>

          <Button size="sm" variant="primary" onClick={() => window.print()}>
            <Printer className="w-3.5 h-3.5" />
            Print / Save PDF
          </Button>
        </div>
      </header>

      {loading || !detail ? (
        <div className="space-y-4">
          <div className="h-32 rounded-[8px] skeleton-shimmer" />
          <div className="h-48 rounded-[8px] skeleton-shimmer" />
        </div>
      ) : (
        <div className="space-y-7">
          {/* Event Banner & Honest Verification Sign-off */}
          <section className="surface-card p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono-num text-xs font-semibold text-[#53574F]">
                  {detail.summary.code}
                </span>
                <Badge tone="neutral">{detail.summary.event_type}</Badge>
              </div>
              <h2 className="font-editorial text-2xl font-medium text-[#242722] mt-1">
                {detail.summary.name}
              </h2>
              <p className="text-xs text-[#4D5149] mt-1">
                {formatShortDate(detail.summary.event_date)} · {detail.summary.start_time}–
                {detail.summary.end_time} · {detail.summary.venue_name} ({detail.summary.location})
              </p>
            </div>

            <div className="flex flex-col items-start md:items-end gap-1">
              <span className="font-mono-num text-[10px] uppercase tracking-wider text-[#62665E]">
                Independent Verification Sign-Off
              </span>
              <Badge
                dot
                tone={
                  detail.summary.verification_status === "verified"
                    ? "olive"
                    : detail.summary.verification_status === "failed"
                      ? "burnt"
                      : "ochre"
                }
              >
                {detail.summary.verification_status === "verified" ? (
                  <ShieldCheck className="w-3.5 h-3.5" />
                ) : detail.summary.verification_status === "failed" ? (
                  <ShieldX className="w-3.5 h-3.5" />
                ) : (
                  <Clock3 className="w-3.5 h-3.5" />
                )}
                {detail.summary.verification_status.replace("_", " ").toUpperCase()}
              </Badge>
            </div>
          </section>

          {/* Summary KPI Strip */}
          <section className="surface-card grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-[#DCD9D0] overflow-hidden">
            <div className="p-4">
              <span className="font-mono-num text-[11px] uppercase text-[#62665E]">
                Sanctioned Budget
              </span>
              <div className="font-mono-num text-2xl font-medium text-[#242722] mt-1">
                {formatINR(detail.summary.allocated_budget)}
              </div>
            </div>
            <div className="p-4 border-l border-[#DCD9D0] lg:border-l-0">
              <span className="font-mono-num text-[11px] uppercase text-[#62665E]">
                Actual Spend
              </span>
              <div
                className={`font-mono-num text-2xl font-medium mt-1 ${
                  totalActual > detail.summary.allocated_budget
                    ? "text-[#D76543]"
                    : "text-[#242722]"
                }`}
              >
                {formatINR(totalActual)}
              </div>
              <p className="text-[11px] text-[#62665E] mt-1 font-mono-num">
                Planned: {formatINR(totalPlanned)}
              </p>
            </div>
            <div className="p-4">
              <span className="font-mono-num text-[11px] uppercase text-[#62665E]">
                Task Completion
              </span>
              <div className="font-mono-num text-2xl font-medium text-[#242722] mt-1">
                {completedTasks}/{detail.tasks.length} ({taskPct}%)
              </div>
            </div>
            <div className="p-4 border-l border-[#DCD9D0] lg:border-l-0">
              <span className="font-mono-num text-[11px] uppercase text-[#62665E]">
                Checklist &amp; Milestones
              </span>
              <div className="font-mono-num text-2xl font-medium text-[#242722] mt-1">
                {completedChecklist}/{detail.checklist_items.length} ·{" "}
                {detail.milestones.length}M
              </div>
            </div>
          </section>

          {/* Planned vs Actual Expenses Table */}
          <section className="space-y-3">
            <h3 className="font-editorial text-xl font-medium text-[#242722] border-b border-[#DCD9D0] pb-2">
              Planned vs Actual Expenditure
            </h3>
            {detail.budget_items.length === 0 ? (
              <EmptyState
                title="No budget entries recorded"
                description="Add budget lines in Event Workspace or approve a Mastermind plan to populate financial variance."
              />
            ) : (
              <div className="surface-card overflow-x-auto">
                <table className="w-full text-left border-collapse text-[13px]">
                  <thead>
                    <tr className="border-b border-[#DCD9D0] bg-[#ECE9E0]/60 font-mono-num text-[11px] uppercase text-[#53574F]">
                      <th className="py-2.5 px-4 font-medium">Category</th>
                      <th className="py-2.5 px-4 font-medium text-right">Planned</th>
                      <th className="py-2.5 px-4 font-medium text-right">Actual</th>
                      <th className="py-2.5 px-4 font-medium text-right">Variance</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#DCD9D0]">
                    {detail.budget_items.map((b) => {
                      const diff = b.planned_amount - b.actual_amount;
                      return (
                        <tr key={b.id}>
                          <td className="py-2.5 px-4">
                            <div className="font-medium text-[#242722]">{b.category}</div>
                            <div className="text-xs text-[#62665E]">
                              {b.notes || b.vendor}
                            </div>
                          </td>
                          <td className="py-2.5 px-4 text-right font-mono-num">
                            {formatINR(b.planned_amount)}
                          </td>
                          <td className="py-2.5 px-4 text-right font-mono-num font-medium">
                            {formatINR(b.actual_amount)}
                          </td>
                          <td
                            className={`py-2.5 px-4 text-right font-mono-num ${
                              diff < 0 ? "text-[#D76543]" : "text-[#565E4A]"
                            }`}
                          >
                            {diff >= 0 ? `+${formatINR(diff)}` : formatINR(diff)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Verification Results & Lessons Learned */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="surface-card p-5 space-y-3">
              <h3 className="font-editorial text-xl font-medium text-[#242722] border-b border-[#DCD9D0] pb-2">
                Verification Summary ({detail.checks.length})
              </h3>
              {detail.checks.length === 0 ? (
                <p className="text-xs text-[#62665E]">
                  Verification has not yet been run for this event. Open Verification Centre to run Devil&apos;s Advocate checks.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {detail.checks.map((c) => (
                    <div key={c.id} className="text-xs space-y-0.5 border-b border-[#DCD9D0] pb-2 last:border-b-0">
                      <div className="flex items-center gap-2">
                        <Badge
                          tone={
                            c.status === "passed"
                              ? "olive"
                              : c.severity === "critical"
                                ? "burnt"
                                : "ochre"
                          }
                          mono
                        >
                          {c.rule_code}
                        </Badge>
                        <span className="font-medium text-[#242722]">{c.title}</span>
                      </div>
                      <p className="text-[#4D5149]">{c.explanation}</p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="surface-card p-5 space-y-3">
              <h3 className="font-editorial text-xl font-medium text-[#242722] border-b border-[#DCD9D0] pb-2">
                Operational Takeaways &amp; Lessons Learned
              </h3>
              {lessons.length === 0 ? (
                <p className="text-xs text-[#62665E]">
                  No operational data recorded yet to derive post-event takeaways.
                </p>
              ) : (
                <ul className="space-y-2 text-[13px] text-[#242722] list-disc pl-5">
                  {lessons.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
