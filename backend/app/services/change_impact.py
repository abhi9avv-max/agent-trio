"""Change Impact Engine — Deterministic impact simulation and human-approved commits."""

from app.models import Event
from app.schemas import (
    AffectedCategorySchema,
    ChangeImpactDataSchema,
    ChangeSimulateRequest,
)


def simulate_change_impact(
    event: Event, req: ChangeSimulateRequest
) -> ChangeImpactDataSchema:
    before_budget = event.allocated_budget
    after_budget = req.new_allocated_budget if req.new_allocated_budget is not None else before_budget

    before_planned_total = sum(b.planned_amount for b in event.budget_items)
    before_actual_total = sum(b.actual_amount for b in event.budget_items)

    before_attendees = event.expected_attendees
    after_attendees = (
        req.new_expected_attendees
        if req.new_expected_attendees is not None
        else before_attendees
    )

    affected_categories: list[AffectedCategorySchema] = []
    target_category_label = req.target_category.strip()
    after_planned_total = before_planned_total + req.cost_delta

    selected_item = None
    if req.budget_item_id is not None:
        selected_item = next(
            (b for b in event.budget_items if b.id == req.budget_item_id), None
        )
        if selected_item is not None:
            target_category_label = selected_item.category
            affected_categories.append(
                AffectedCategorySchema(
                    category=selected_item.category,
                    before_planned=selected_item.planned_amount,
                    after_planned=max(0, selected_item.planned_amount + req.cost_delta),
                    delta=req.cost_delta,
                    note=req.reason or "Direct line-item cost revision",
                )
            )
    elif req.cost_delta != 0:
        target_category_label = target_category_label or "Venue / Production Adjustment"
        affected_categories.append(
            AffectedCategorySchema(
                category=target_category_label,
                before_planned=0,
                after_planned=max(0, req.cost_delta),
                delta=req.cost_delta,
                note=req.reason or "New cost line adjustment",
            )
        )

    before_remaining = before_budget - before_planned_total
    after_remaining = after_budget - after_planned_total

    # Rebalancing suggestions if remaining budget turns negative or tight
    rebalancing_suggestions: list[str] = []
    if after_remaining < 0:
        shortfall = abs(after_remaining)
        rebalancing_suggestions.append(
            f"Projected planned spend exceeds budget by ₹{shortfall:,}. Raise total budget to ₹{after_planned_total:,} or trim discretionary lines."
        )
        reserve_items = [
            b for b in event.budget_items if "contingency" in b.category.lower() or "reserve" in b.category.lower()
        ]
        if reserve_items and reserve_items[0].planned_amount > 0:
            usable = min(shortfall, reserve_items[0].planned_amount)
            rebalancing_suggestions.append(
                f"Reallocate ₹{usable:,} from '{reserve_items[0].category}' to absorb part of the variance."
            )
        other_items = [
            b
            for b in event.budget_items
            if (selected_item is None or b.id != selected_item.id)
            and "contingency" not in b.category.lower()
            and b.planned_amount > 0
        ]
        if other_items:
            top = max(other_items, key=lambda x: x.planned_amount)
            rebalancing_suggestions.append(
                f"Review '{top.category}' (₹{top.planned_amount:,} planned) for scope trim or vendor renegotiation."
            )
    elif req.cost_delta > 0:
        rebalancing_suggestions.append(
            f"Budget absorbs +₹{req.cost_delta:,} within ceiling; ₹{after_remaining:,} unallocated margin remains."
        )

    # Identify affected tasks based on cost/guest changes
    affected_tasks: list[str] = []
    attendee_delta = after_attendees - before_attendees
    for task in event.tasks:
        t_lower = f"{task.title} {task.category}".lower()
        if req.cost_delta != 0 and any(
            kw in t_lower for kw in ("budget", "vendor", "venue", "sound", "stage", "quote", "catering")
        ):
            affected_tasks.append(f"{task.title} ({task.owner})")
        elif attendee_delta != 0 and any(
            kw in t_lower for kw in ("seating", "overflow", "ticket", "crowd", "security", "catering", "wi-fi", "snack", "volunteer")
        ):
            affected_tasks.append(f"{task.title} ({task.owner})")

    if not affected_tasks and (req.cost_delta != 0 or attendee_delta != 0):
        affected_tasks.append("Review vendor SLAs and run-of-show staffing ratios against updated parameters.")

    # Deterministic risk projection
    risk_findings: list[str] = []
    if after_planned_total > after_budget:
        risk_findings.append(
            f"BUD-001 CRITICAL: Planned total (₹{after_planned_total:,}) exceeds budget ceiling (₹{after_budget:,}) by ₹{after_planned_total - after_budget:,}."
        )
    if before_actual_total > after_budget:
        risk_findings.append(
            f"BUD-002 CRITICAL: Actual expenditure (₹{before_actual_total:,}) exceeds proposed ceiling (₹{after_budget:,})."
        )
    if event.venue_capacity is not None and after_attendees > event.venue_capacity:
        risk_findings.append(
            f"CAP-001 CRITICAL: Projected attendees ({after_attendees}) exceed venue capacity ({event.venue_capacity})."
        )

    projected_status = "failed" if risk_findings else "needs_review"

    summary_parts: list[str] = []
    if req.cost_delta != 0:
        sign = "+" if req.cost_delta > 0 else ""
        summary_parts.append(
            f"{target_category_label} cost shifts by {sign}₹{req.cost_delta:,}"
        )
    if after_budget != before_budget:
        summary_parts.append(
            f"budget ceiling moves from ₹{before_budget:,} to ₹{after_budget:,}"
        )
    if attendee_delta != 0:
        summary_parts.append(
            f"expected attendance changes from {before_attendees} to {after_attendees}"
        )
    if not summary_parts:
        summary_parts.append("No numeric parameter deltas supplied")

    impact_summary = (
        f"Proposed change for {event.name}: {'; '.join(summary_parts)}. "
        f"Remaining unallocated budget changes from ₹{before_remaining:,} to ₹{after_remaining:,}."
    )

    return ChangeImpactDataSchema(
        before_budget=before_budget,
        after_budget=after_budget,
        before_planned_total=before_planned_total,
        after_planned_total=after_planned_total,
        before_actual_total=before_actual_total,
        before_remaining=before_remaining,
        after_remaining=after_remaining,
        before_attendees=before_attendees,
        after_attendees=after_attendees,
        venue_capacity=event.venue_capacity,
        budget_item_id=selected_item.id if selected_item else None,
        target_category=target_category_label,
        cost_delta=req.cost_delta,
        reason=req.reason,
        impact_summary=impact_summary,
        affected_categories=affected_categories,
        rebalancing_suggestions=rebalancing_suggestions,
        affected_tasks=affected_tasks[:6],
        risk_findings=risk_findings,
        projected_verification_status=projected_status,
    )
