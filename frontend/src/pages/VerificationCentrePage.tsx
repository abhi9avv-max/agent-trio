import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Check,
  Loader2,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  ShieldX,
  Sparkles,
} from "lucide-react";
import type { AttentionItem, EventSummary, SystemStatus } from "../types/operations";
import {
  fetchAllVerificationChecks,
  runEventVerification,
  toggleAcknowledgeCheck,
} from "../lib/api";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { EmptyState } from "../components/ui/EmptyState";

interface VerificationCentrePageProps {
  events: EventSummary[];
  system: SystemStatus;
  onVerificationChanged: () => void;
  onOpenEventWorkspace: (eventId: number) => void;
  onNotify: (tone: "success" | "error" | "info", text: string) => void;
}

export function VerificationCentrePage({
  events,
  system,
  onVerificationChanged,
  onOpenEventWorkspace,
  onNotify,
}: VerificationCentrePageProps) {
  const [selectedEventId, setSelectedEventId] = useState<number>(events[0]?.id ?? 0);
  const [checks, setChecks] = useState<AttentionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [acknowledgingId, setAcknowledgingId] = useState<number | null>(null);
  const [aiReviewNotice, setAiReviewNotice] = useState<string | null>(null);

  const activeEvent = events.find((e) => e.id === selectedEventId) ?? events[0];

  async function loadChecks(evId: number) {
    if (!evId) {
      setChecks([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const rows = await fetchAllVerificationChecks(evId);
      setChecks(rows);
    } catch (err: unknown) {
      onNotify(
        "error",
        err instanceof Error ? err.message : "Failed to load verification checks."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (activeEvent) {
      loadChecks(activeEvent.id);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeEvent?.id]);

  async function handleRunVerification() {
    if (!activeEvent || running) return;
    setRunning(true);
    setAiReviewNotice(null);
    try {
      const res = await runEventVerification(activeEvent.id);
      setChecks(res.checks);
      setAiReviewNotice(
        res.ai_review_ran
          ? "Live Gemini qualitative review completed alongside deterministic checks."
          : "Deterministic Python rules executed. AI qualitative review skipped (Demo Mode / no live Gemini key)."
      );
      onVerificationChanged();
      onNotify(
        res.failed_count > 0 ? "error" : "success",
        `Verification ${res.verification_status.toUpperCase()}: ${res.passed_count} passed, ${res.failed_count} failed, ${res.warning_count} warnings.`
      );
    } catch (err: unknown) {
      onNotify(
        "error",
        err instanceof Error ? err.message : "Verification run failed."
      );
    } finally {
      setRunning(false);
    }
  }

  async function handleToggleAck(checkId: number) {
    setAcknowledgingId(checkId);
    try {
      const updated = await toggleAcknowledgeCheck(checkId);
      setChecks((prev) => prev.map((c) => (c.id === checkId ? updated : c)));
      onVerificationChanged();
      onNotify(
        "info",
        updated.acknowledged
          ? `${updated.rule_code} acknowledged.`
          : `${updated.rule_code} reopened.`
      );
    } catch (err: unknown) {
      onNotify(
        "error",
        err instanceof Error ? err.message : "Failed to update check."
      );
    } finally {
      setAcknowledgingId(null);
    }
  }

  const deterministicChecks = checks.filter((c) => c.source !== "ai_qualitative");
  const aiChecks = checks.filter((c) => c.source === "ai_qualitative");
  const failedCount = deterministicChecks.filter((c) => c.status === "failed").length;
  const warningCount = deterministicChecks.filter((c) => c.status === "warning").length;
  const passedCount = deterministicChecks.filter((c) => c.status === "passed").length;

  return (
    <div className="animate-panel space-y-6">
      <header className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between border-b border-[#DCD9D0] pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="font-mono-num text-[11px] uppercase tracking-[0.14em] text-[#62665E]">
              Agent 3 · Independent Audit
            </span>
            <Badge tone="burnt" mono>
              DEVIL&apos;S ADVOCATE
            </Badge>
          </div>
          <h1 className="font-editorial text-[34px] leading-[1.08] font-normal text-[#242722]">
            Verification Centre
          </h1>
          <p className="text-[14px] text-[#4D5149] mt-1.5 max-w-2xl">
            Deterministic Python rule validation for budget totals, capacity ceilings,
            schedule overlaps, task ownership, and readiness—kept strictly separate from AI review.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            aria-label="Select event to verify"
            value={activeEvent?.id ?? ""}
            onChange={(e) => setSelectedEventId(Number(e.target.value))}
            className="h-9 px-3 text-xs bg-[#FAF9F5] border border-[#DCD9D0] rounded-[7px] text-[#242722]"
          >
            {events.map((ev) => (
              <option key={ev.id} value={ev.id}>
                {ev.code} · {ev.name}
              </option>
            ))}
          </select>

          {activeEvent && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => onOpenEventWorkspace(activeEvent.id)}
            >
              Open Workspace
            </Button>
          )}

          <Button
            variant="accent"
            size="md"
            disabled={!activeEvent || running}
            onClick={handleRunVerification}
          >
            {running ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Auditing Rules...
              </>
            ) : (
              <>
                <ShieldCheck className="w-4 h-4" />
                Run Verification
              </>
            )}
          </Button>
        </div>
      </header>

      {activeEvent && (
        <div className="surface-card grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-[#DCD9D0] overflow-hidden">
          <div className="p-4">
            <span className="font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#62665E]">
              Gate Status
            </span>
            <div className="mt-2">
              <Badge
                dot
                tone={
                  activeEvent.verification_status === "verified"
                    ? "olive"
                    : activeEvent.verification_status === "failed"
                      ? "burnt"
                      : "ochre"
                }
              >
                {activeEvent.verification_status === "verified" ? (
                  <ShieldCheck className="w-3.5 h-3.5" />
                ) : (
                  <ShieldX className="w-3.5 h-3.5" />
                )}
                {activeEvent.verification_status.replace("_", " ").toUpperCase()}
              </Badge>
            </div>
          </div>
          <div className="p-4 border-l border-[#DCD9D0] lg:border-l-0">
            <span className="font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#62665E]">
              Failed Checks
            </span>
            <div
              className={`mt-1.5 font-editorial text-3xl leading-none ${
                failedCount > 0 ? "text-[#D76543]" : "text-[#565E4A]"
              }`}
            >
              {failedCount}
            </div>
          </div>
          <div className="p-4">
            <span className="font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#62665E]">
              Warnings
            </span>
            <div className="mt-1.5 font-editorial text-3xl leading-none text-[#8B5A19]">
              {warningCount}
            </div>
          </div>
          <div className="p-4 border-l border-[#DCD9D0] lg:border-l-0">
            <span className="font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#62665E]">
              Passed Rules
            </span>
            <div className="mt-1.5 font-editorial text-3xl leading-none text-[#565E4A]">
              {passedCount}
            </div>
          </div>
        </div>
      )}

      {aiReviewNotice && (
        <div className="border border-[#DCD9D0] bg-[#FAF9F5] rounded-[8px] px-4 py-3 text-xs text-[#4D5149]">
          {aiReviewNotice}
        </div>
      )}

      {/* Section 1: Deterministic Python Verification */}
      <section className="space-y-3">
        <div className="flex items-center justify-between border-b border-[#DCD9D0] pb-2">
          <h2 className="font-editorial text-2xl font-medium text-[#242722]">
            Deterministic Rule Checks (Python Engine)
          </h2>
          <Badge tone="olive" mono>
            ARITHMETIC &amp; SCHEDULE VERIFIED IN PYTHON
          </Badge>
        </div>

        {loading ? (
          <div className="space-y-3">
            <div className="h-24 rounded-[8px] skeleton-shimmer" />
            <div className="h-24 rounded-[8px] skeleton-shimmer" />
          </div>
        ) : deterministicChecks.length === 0 ? (
          <EmptyState
            title="No verification run recorded yet"
            description="Click 'Run Verification' above to evaluate capacity, budget totals, deadlines, owners, and checklist completeness."
          />
        ) : (
          <div className="surface-card divide-y divide-[#DCD9D0] overflow-hidden">
            {deterministicChecks.map((c) => {
              const isPassed = c.status === "passed";
              const isCritical = c.severity === "critical";
              return (
                <div key={c.id} className="p-4 sm:px-5 flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge
                        tone={isPassed ? "olive" : isCritical ? "burnt" : "ochre"}
                        mono
                      >
                        {isPassed ? (
                          <ShieldCheck className="w-3 h-3" />
                        ) : isCritical ? (
                          <ShieldAlert className="w-3 h-3" />
                        ) : (
                          <AlertTriangle className="w-3 h-3" />
                        )}
                        {c.status.toUpperCase()}
                      </Badge>
                      <Badge tone="neutral" mono>
                        {c.rule_code}
                      </Badge>
                    </div>
                    <h3 className="text-[15px] font-semibold text-[#242722]">{c.title}</h3>
                    <p className="text-[13px] text-[#4D5149]">{c.explanation}</p>
                    {c.suggested_correction && (
                      <p className="text-xs text-[#242722] pt-1">
                        <span className="font-mono-num uppercase text-[10px] text-[#62665E] mr-2">
                          Suggested Fix
                        </span>
                        {c.suggested_correction}
                      </p>
                    )}
                  </div>

                  {!isPassed && (
                    <Button
                      size="sm"
                      variant={c.acknowledged ? "ghost" : "secondary"}
                      disabled={acknowledgingId === c.id}
                      onClick={() => handleToggleAck(c.id)}
                      className="shrink-0 self-start"
                    >
                      {c.acknowledged ? (
                        <>
                          <RotateCcw className="w-3.5 h-3.5" />
                          Reopen
                        </>
                      ) : (
                        <>
                          <Check className="w-3.5 h-3.5" />
                          Acknowledge
                        </>
                      )}
                    </Button>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Section 2: Separated AI Qualitative Risk Review */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DCD9D0] pb-2">
          <h2 className="font-editorial text-xl font-medium text-[#242722]">
            AI Qualitative Risk Review
          </h2>
          <Badge tone={system.demo_mode ? "ochre" : "ink"} mono>
            <Sparkles className="w-3 h-3" />
            {system.demo_mode ? "OFFLINE / DEMO MODE (NO AI CALL)" : system.provider_label}
          </Badge>
        </div>

        {aiChecks.length === 0 ? (
          <div className="border border-dashed border-[#C9C5BA] bg-[#FAF9F5]/60 rounded-[8px] p-5 text-[13px] text-[#4D5149]">
            {system.demo_mode
              ? "Qualitative AI review only runs when a live Gemini API key is configured. Deterministic Python checks above remain 100% active and authoritative."
              : "No additional qualitative AI risks flagged on the latest verification run."}
          </div>
        ) : (
          <div className="surface-card divide-y divide-[#DCD9D0]">
            {aiChecks.map((c) => (
              <div key={c.id} className="p-4 space-y-1">
                <div className="flex items-center gap-2">
                  <Badge tone="ink" mono>
                    {c.rule_code} · AI QUALITATIVE
                  </Badge>
                </div>
                <div className="text-[14px] font-medium text-[#242722]">{c.title}</div>
                <p className="text-xs text-[#4D5149]">{c.explanation}</p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
