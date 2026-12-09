import { useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  GitCompareArrows,
  Loader2,
  ShieldAlert,
} from "lucide-react";
import type {
  ChangeProposal,
  EventDetail,
  EventSummary,
} from "../types/operations";
import {
  approveChangeProposal,
  fetchChangeProposals,
  fetchEventDetail,
  simulateChangeImpact,
} from "../lib/api";
import { formatINR } from "../lib/format";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { EmptyState } from "../components/ui/EmptyState";

interface ChangeImpactPageProps {
  events: EventSummary[];
  onChangeApproved: () => void;
  onOpenEventWorkspace: (eventId: number) => void;
  onNotify: (tone: "success" | "error" | "info", text: string) => void;
}

export function ChangeImpactPage({
  events,
  onChangeApproved,
  onOpenEventWorkspace,
  onNotify,
}: ChangeImpactPageProps) {
  const [selectedEventId, setSelectedEventId] = useState<number>(events[0]?.id ?? 0);
  const [detail, setDetail] = useState<EventDetail | null>(null);
  const [proposals, setProposals] = useState<ChangeProposal[]>([]);
  const [loading, setLoading] = useState(true);
  const [simulating, setSimulating] = useState(false);
  const [approvingId, setApprovingId] = useState<number | null>(null);

  // Simulator Inputs
  const [budgetItemId, setBudgetItemId] = useState<string>("new");
  const [targetCategory, setTargetCategory] = useState("Venue & Staging Cost");
  const [costDelta, setCostDelta] = useState("10000");
  const [newBudget, setNewBudget] = useState("");
  const [newAttendees, setNewAttendees] = useState("");
  const [reason, setReason] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const activeEvent = events.find((e) => e.id === selectedEventId) ?? events[0];

  async function loadData(evId: number) {
    if (!evId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [evDetail, propList] = await Promise.all([
        fetchEventDetail(evId),
        fetchChangeProposals(evId),
      ]);
      setDetail(evDetail);
      setProposals(propList);
      setNewBudget(String(evDetail.summary.allocated_budget));
      setNewAttendees(String(evDetail.summary.expected_attendees));
      setBudgetItemId(
        evDetail.budget_items[0] ? String(evDetail.budget_items[0].id) : "new"
      );
    } catch (err: unknown) {
      onNotify(
        "error",
        err instanceof Error ? err.message : "Failed to load change impact context."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (activeEvent) {
      loadData(activeEvent.id);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeEvent?.id]);

  async function handleSimulate(e: FormEvent) {
    e.preventDefault();
    if (!detail || simulating) return;
    setFormError(null);

    const deltaNum = Number(costDelta || 0);
    if (!Number.isInteger(deltaNum)) {
      setFormError("Cost delta must be a whole INR number.");
      return;
    }
    const parsedBudget = newBudget.trim() ? Number(newBudget) : undefined;
    if (parsedBudget !== undefined && (!Number.isInteger(parsedBudget) || parsedBudget <= 0)) {
      setFormError("New budget ceiling must be a positive whole number.");
      return;
    }
    const parsedAttendees = newAttendees.trim() ? Number(newAttendees) : undefined;
    if (
      parsedAttendees !== undefined &&
      (!Number.isInteger(parsedAttendees) || parsedAttendees < 1)
    ) {
      setFormError("Expected attendees must be at least 1.");
      return;
    }

    setSimulating(true);
    try {
      const proposal = await simulateChangeImpact(detail.summary.id, {
        budget_item_id: budgetItemId === "new" ? undefined : Number(budgetItemId),
        target_category: budgetItemId === "new" ? targetCategory.trim() : "",
        cost_delta: deltaNum,
        new_allocated_budget: parsedBudget,
        new_expected_attendees: parsedAttendees,
        reason: reason.trim(),
      });
      setProposals((prev) => [proposal, ...prev]);
      onNotify(
        "info",
        `Impact Proposal #${proposal.id} simulated. Review before-and-after impact before approving.`
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Simulation failed.";
      setFormError(msg);
      onNotify("error", msg);
    } finally {
      setSimulating(false);
    }
  }

  async function handleApprove(proposalId: number) {
    if (!detail || approvingId !== null) return;
    setApprovingId(proposalId);
    try {
      const updated = await approveChangeProposal(detail.summary.id, proposalId);
      setProposals((prev) => prev.map((p) => (p.id === proposalId ? updated : p)));
      await loadData(detail.summary.id);
      onChangeApproved();
      onNotify(
        "success",
        `Change Proposal #${proposalId} approved and committed to SQLite.`
      );
    } catch (err: unknown) {
      onNotify(
        "error",
        err instanceof Error ? err.message : "Failed to approve change proposal."
      );
    } finally {
      setApprovingId(null);
    }
  }

  const latestProposal = proposals[0] ?? null;
  const inputClass =
    "w-full bg-[#FAF9F5] border border-[#DCD9D0] rounded-[7px] px-3 py-2 text-[13px] text-[#242722]";

  return (
    <div className="animate-panel space-y-6">
      <header className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between border-b border-[#DCD9D0] pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="font-mono-num text-[11px] uppercase tracking-[0.14em] text-[#62665E]">
              Signature Workflow · Human-in-the-Loop
            </span>
            <Badge tone="burnt" mono>
              CHANGE IMPACT ENGINE
            </Badge>
          </div>
          <h1 className="font-editorial text-[34px] leading-[1.08] font-normal text-[#242722]">
            Change Impact Simulator
          </h1>
          <p className="text-[14px] text-[#4D5149] mt-1.5 max-w-2xl">
            Model sudden venue cost hikes, budget revisions, or guest count shifts.
            Inspect before-and-after math, affected tasks, and risks before approving any database change.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select event"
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
        </div>
      </header>

      {loading ? (
        <div className="space-y-4">
          <div className="h-44 rounded-[8px] skeleton-shimmer" />
          <div className="h-52 rounded-[8px] skeleton-shimmer" />
        </div>
      ) : !detail ? (
        <EmptyState
          title="No events available"
          description="Create an event first to simulate budget or attendance changes."
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Left: Simulator Controls */}
          <form
            onSubmit={handleSimulate}
            className="xl:col-span-5 surface-card p-5 space-y-4"
          >
            <div className="border-b border-[#DCD9D0] pb-2.5 flex items-center justify-between">
              <h2 className="font-editorial text-xl font-medium text-[#242722]">
                Proposed Change Parameters
              </h2>
              <GitCompareArrows className="w-4 h-4 text-[#D76543]" />
            </div>

            {formError && (
              <div className="text-xs text-[#B5492B] bg-[#F7E8E3] border border-[#D76543] rounded-[6px] p-2.5">
                {formError}
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-[#242722] mb-1">
                Target Cost Category
              </label>
              <select
                value={budgetItemId}
                onChange={(e) => setBudgetItemId(e.target.value)}
                className={inputClass}
              >
                {detail.budget_items.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.category} (Planned: {formatINR(b.planned_amount)})
                  </option>
                ))}
                <option value="new">+ New Cost / Venue Adjustment Line</option>
              </select>
            </div>

            {budgetItemId === "new" && (
              <div>
                <label className="block text-xs font-medium text-[#242722] mb-1">
                  New Adjustment Label
                </label>
                <input
                  type="text"
                  value={targetCategory}
                  onChange={(e) => setTargetCategory(e.target.value)}
                  className={inputClass}
                />
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-[#242722] mb-1">
                  Category Cost Change (₹)
                </label>
                <input
                  type="number"
                  step={1}
                  value={costDelta}
                  onChange={(e) => setCostDelta(e.target.value)}
                  className={`${inputClass} font-mono-num`}
                />
                <p className="text-[11px] text-[#62665E] mt-1">
                  Use +10000 for increase, -5000 for reduction.
                </p>
              </div>

              <div>
                <label className="block text-xs font-medium text-[#242722] mb-1">
                  Event Budget Ceiling (₹)
                </label>
                <input
                  type="number"
                  min={1}
                  step={1}
                  value={newBudget}
                  onChange={(e) => setNewBudget(e.target.value)}
                  className={`${inputClass} font-mono-num`}
                />
                <p className="text-[11px] text-[#62665E] mt-1">
                  Current: {formatINR(detail.summary.allocated_budget)}
                </p>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#242722] mb-1">
                Expected Guest Count
              </label>
              <input
                type="number"
                min={1}
                step={1}
                value={newAttendees}
                onChange={(e) => setNewAttendees(e.target.value)}
                className={`${inputClass} font-mono-num`}
              />
              <p className="text-[11px] text-[#62665E] mt-1">
                Current: {detail.summary.expected_attendees}
                {detail.summary.venue_capacity !== null
                  ? ` · Venue capacity: ${detail.summary.venue_capacity}`
                  : ""}
              </p>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#242722] mb-1">
                Reason / Vendor Note
              </label>
              <input
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Venue added ₹10,000 generator & security surcharge"
                className={inputClass}
              />
            </div>

            <Button
              type="submit"
              variant="accent"
              className="w-full"
              disabled={simulating}
            >
              {simulating ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Calculating Impact...
                </>
              ) : (
                <>
                  <GitCompareArrows className="w-4 h-4" />
                  Simulate Change Impact
                </>
              )}
            </Button>
          </form>

          {/* Right: Before vs After Comparison & Approval */}
          <div className="xl:col-span-7 space-y-5">
            {!latestProposal ? (
              <EmptyState
                title="No change simulation run yet"
                description="Adjust venue cost, budget ceiling, or guest count on the left and click 'Simulate Change Impact' to preview before-and-after consequences."
              />
            ) : (
              <div key={latestProposal.id} className="animate-panel space-y-5">
                <div
                  className={`border rounded-[10px] p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
                    latestProposal.status === "approved"
                      ? "border-[#C9D1BE] bg-[#E9ECE4]/75"
                      : "border-[#E5D0B1] bg-[#F6EDE0]/85"
                  }`}
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <Badge
                        tone={latestProposal.status === "approved" ? "olive" : "ochre"}
                        mono
                        dot
                      >
                        {latestProposal.status === "approved"
                          ? "APPROVED & COMMITTED"
                          : "SIMULATION · AWAITING APPROVAL"}
                      </Badge>
                      <span className="font-mono-num text-xs text-[#53574F]">
                        Proposal #{latestProposal.id}
                      </span>
                    </div>
                    <p className="text-[13px] text-[#242722]">
                      {latestProposal.data.impact_summary}
                    </p>
                  </div>

                  {latestProposal.status !== "approved" ? (
                    <Button
                      variant="primary"
                      disabled={approvingId === latestProposal.id}
                      onClick={() => handleApprove(latestProposal.id)}
                      className="shrink-0"
                    >
                      {approvingId === latestProposal.id ? (
                        <>
                          <Loader2 className="w-4 h-4 animate-spin" />
                          Committing...
                        </>
                      ) : (
                        <>
                          <CheckCircle2 className="w-4 h-4" />
                          Approve &amp; Apply Changes
                        </>
                      )}
                    </Button>
                  ) : (
                    <Badge tone="olive">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Committed
                    </Badge>
                  )}
                </div>

                {/* Before vs After Grid */}
                <div className="surface-card grid grid-cols-1 sm:grid-cols-2 divide-y sm:divide-y-0 sm:divide-x divide-[#DCD9D0]">
                  <div className="p-4 space-y-2">
                    <span className="font-mono-num text-[10px] uppercase tracking-wider text-[#62665E]">
                      Budget Ceiling (Before → After)
                    </span>
                    <div className="flex items-center gap-2 font-mono-num text-base font-medium">
                      <span className="text-[#53574F]">
                        {formatINR(latestProposal.data.before_budget)}
                      </span>
                      <ArrowRight className="w-3.5 h-3.5 text-[#62665E]" />
                      <span className="text-[#242722]">
                        {formatINR(latestProposal.data.after_budget)}
                      </span>
                    </div>
                  </div>

                  <div className="p-4 space-y-2">
                    <span className="font-mono-num text-[10px] uppercase tracking-wider text-[#62665E]">
                      Remaining Margin (Before → After)
                    </span>
                    <div className="flex items-center gap-2 font-mono-num text-base font-medium">
                      <span className="text-[#53574F]">
                        {formatINR(latestProposal.data.before_remaining)}
                      </span>
                      <ArrowRight className="w-3.5 h-3.5 text-[#62665E]" />
                      <span
                        className={
                          latestProposal.data.after_remaining < 0
                            ? "text-[#D76543]"
                            : "text-[#565E4A]"
                        }
                      >
                        {formatINR(latestProposal.data.after_remaining)}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Risks & Rebalancing */}
                {latestProposal.data.risk_findings.length > 0 && (
                  <div className="border border-[#D76543] bg-[#F7E8E3] rounded-[9px] p-4 space-y-2">
                    <div className="flex items-center gap-2 text-xs font-semibold text-[#242722]">
                      <ShieldAlert className="w-4 h-4 text-[#D76543]" />
                      Deterministic Validation Warnings on Simulated State
                    </div>
                    <ul className="space-y-1 text-xs text-[#242722] list-disc pl-5">
                      {latestProposal.data.risk_findings.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="surface-card p-4 space-y-2">
                    <h3 className="font-editorial text-lg font-medium text-[#242722]">
                      Rebalancing Recommendations
                    </h3>
                    {latestProposal.data.rebalancing_suggestions.length === 0 ? (
                      <p className="text-xs text-[#62665E]">No budget shortfall detected.</p>
                    ) : (
                      <ul className="space-y-1.5 text-xs text-[#4D5149] list-disc pl-4">
                        {latestProposal.data.rebalancing_suggestions.map((s, i) => (
                          <li key={i}>{s}</li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div className="surface-card p-4 space-y-2">
                    <h3 className="font-editorial text-lg font-medium text-[#242722]">
                      Affected Tasks &amp; Teams
                    </h3>
                    {latestProposal.data.affected_tasks.length === 0 ? (
                      <p className="text-xs text-[#62665E]">No direct task scope conflicts flagged.</p>
                    ) : (
                      <ul className="space-y-1.5 text-xs text-[#4D5149] list-disc pl-4">
                        {latestProposal.data.affected_tasks.map((t, i) => (
                          <li key={i}>{t}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>

                {latestProposal.data.affected_categories.length > 0 && (
                  <div className="surface-card p-4 space-y-2">
                    <h3 className="font-editorial text-lg font-medium text-[#242722]">
                      Category Cost Delta
                    </h3>
                    {latestProposal.data.affected_categories.map((cat, idx) => (
                      <div
                        key={idx}
                        className="flex flex-wrap items-center justify-between gap-2 text-xs py-1.5 border-t border-[#DCD9D0] first:border-t-0"
                      >
                        <div>
                          <span className="font-medium text-[#242722]">{cat.category}</span>
                          {cat.note && (
                            <span className="text-[#62665E] ml-2">({cat.note})</span>
                          )}
                        </div>
                        <div className="font-mono-num flex items-center gap-2">
                          <span className="text-[#62665E]">
                            {formatINR(cat.before_planned)}
                          </span>
                          <ArrowRight className="w-3 h-3 text-[#62665E]" />
                          <span className="font-medium text-[#242722]">
                            {formatINR(cat.after_planned)}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {proposals.length > 1 && (
                  <div className="text-xs text-[#62665E] flex items-center gap-2">
                    <AlertTriangle className="w-3.5 h-3.5" />
                    Showing latest proposal #{latestProposal.id} of {proposals.length} total simulations for this event.
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
