"""AGENT 3 — DEVIL'S ADVOCATE: Deterministic Python verification + optional AI qualitative review."""

from collections import defaultdict
import json
from pydantic import BaseModel, Field

from app.config import Settings
from app.models import Event


class QualitativeRiskItem(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    severity: str = Field(default="warning")
    explanation: str = Field(..., min_length=4, max_length=500)
    suggested_correction: str = Field(default="", max_length=400)


class QualitativeReviewSchema(BaseModel):
    risks: list[QualitativeRiskItem] = Field(default_factory=list)


def run_deterministic_verification(event: Event) -> tuple[list[dict[str, str]], str]:
    """
    Evaluate deterministic operational rules for an event.
    Returns (checks_list, verification_status).
    Never marks an event as 'verified' if any check has status='failed'.
    """
    checks: list[dict[str, str]] = []

    # 1. Venue capacity validation (CAP-001)
    if event.venue_capacity is not None and event.expected_attendees > event.venue_capacity:
        overflow = event.expected_attendees - event.venue_capacity
        checks.append(
            {
                "rule_code": "CAP-001",
                "title": f"Expected attendance exceeds venue capacity by {overflow}",
                "severity": "critical",
                "status": "failed",
                "source": "deterministic",
                "explanation": (
                    f"Expected attendees ({event.expected_attendees}) exceed "
                    f"{event.venue_name or event.location} capacity ({event.venue_capacity})."
                ),
                "suggested_correction": (
                    f"Cap registrations at {event.venue_capacity} or move to a larger venue."
                ),
            }
        )

    # 2. Time window & schedule sanity (SCH-001)
    if event.end_time <= event.start_time:
        checks.append(
            {
                "rule_code": "SCH-001",
                "title": "Event end time is not after start time",
                "severity": "critical",
                "status": "failed",
                "source": "deterministic",
                "explanation": f"Configured window {event.start_time}–{event.end_time} is invalid.",
                "suggested_correction": "Update event end time to be strictly after start time.",
            }
        )

    # 3. Budget total & limit validation (BUD-001, BUD-002)
    total_planned = sum(item.planned_amount for item in event.budget_items)
    total_actual = sum(item.actual_amount for item in event.budget_items)

    if total_planned > event.allocated_budget:
        over = total_planned - event.allocated_budget
        checks.append(
            {
                "rule_code": "BUD-001",
                "title": f"Planned allocations exceed budget ceiling by ₹{over:,}",
                "severity": "critical",
                "status": "failed",
                "source": "deterministic",
                "explanation": (
                    f"Sum of planned line items (₹{total_planned:,}) exceeds "
                    f"allocated budget (₹{event.allocated_budget:,})."
                ),
                "suggested_correction": "Use the Change Impact Engine to rebalance categories or raise budget ceiling.",
            }
        )

    if total_actual > event.allocated_budget:
        over = total_actual - event.allocated_budget
        checks.append(
            {
                "rule_code": "BUD-002",
                "title": f"Actual expenditure exceeds budget ceiling by ₹{over:,}",
                "severity": "critical",
                "status": "failed",
                "source": "deterministic",
                "explanation": (
                    f"Recorded actual spend (₹{total_actual:,}) exceeds "
                    f"allocated budget (₹{event.allocated_budget:,})."
                ),
                "suggested_correction": "Log a budget adjustment in Change Impact Engine for organiser approval.",
            }
        )
    elif event.allocated_budget > 0 and total_actual > event.allocated_budget * 0.9:
        pct = round(total_actual / event.allocated_budget * 100, 1)
        checks.append(
            {
                "rule_code": "BUD-003",
                "title": f"Actual spend has consumed {pct}% of budget ceiling",
                "severity": "warning",
                "status": "warning",
                "source": "deterministic",
                "explanation": (
                    f"₹{total_actual:,} spent out of ₹{event.allocated_budget:,}, leaving "
                    f"only ₹{event.allocated_budget - total_actual:,} buffer."
                ),
                "suggested_correction": "Freeze discretionary spend and verify final vendor invoices.",
            }
        )

    # 4. Task deadlines, missing owners, and baseline completeness (SCH-002, OWN-001, PLN-001)
    unassigned_tasks = [
        t for t in event.tasks if not t.owner.strip() or t.owner.strip().lower() in {"unassigned", "tbd"}
    ]
    if unassigned_tasks:
        checks.append(
            {
                "rule_code": "OWN-001",
                "title": f"{len(unassigned_tasks)} task(s) have no assigned owner",
                "severity": "warning",
                "status": "failed",
                "source": "deterministic",
                "explanation": f"First unassigned task: '{unassigned_tasks[0].title}'.",
                "suggested_correction": "Assign a named lead to every task in the Event Workspace.",
            }
        )

    late_tasks = [
        t for t in event.tasks if len(t.due_at) >= 10 and t.due_at[:10] > event.event_date
    ]
    if late_tasks:
        checks.append(
            {
                "rule_code": "SCH-002",
                "title": f"{len(late_tasks)} task(s) have deadlines after event date",
                "severity": "critical",
                "status": "failed",
                "source": "deterministic",
                "explanation": (
                    f"Task '{late_tasks[0].title}' is due {late_tasks[0].due_at} "
                    f"after event date {event.event_date}."
                ),
                "suggested_correction": "Move task deadlines on or before the event date.",
            }
        )

    # 5. Milestone schedule overlap check (SCH-003)
    slot_map: dict[tuple[str, str], list[str]] = defaultdict(list)
    for m in event.milestones:
        slot_map[(m.due_date, m.time_label)].append(m.title)
    overlaps = [(slot, titles) for slot, titles in slot_map.items() if len(titles) > 1]
    if overlaps:
        slot, titles = overlaps[0]
        checks.append(
            {
                "rule_code": "SCH-003",
                "title": f"Milestone overlap on {slot[0]} at {slot[1]}",
                "severity": "critical",
                "status": "failed",
                "source": "deterministic",
                "explanation": f"Conflicting milestones: {', '.join(titles)}.",
                "suggested_correction": "Stagger milestone start times with a changeover buffer.",
            }
        )

    # 6. Checklist & baseline completeness (CHK-001, PLN-001)
    if len(event.tasks) == 0 or len(event.budget_items) == 0:
        checks.append(
            {
                "rule_code": "PLN-001",
                "title": "Event plan is incomplete (missing tasks or budget allocations)",
                "severity": "warning",
                "status": "warning",
                "source": "deterministic",
                "explanation": (
                    f"Currently {len(event.tasks)} task(s) and "
                    f"{len(event.budget_items)} budget line(s) recorded."
                ),
                "suggested_correction": "Run Mastermind AI or add tasks and budget lines manually in Event Workspace.",
            }
        )

    open_checklist = [c for c in event.checklist_items if not c.is_completed]
    if len(event.checklist_items) == 0:
        checks.append(
            {
                "rule_code": "CHK-001",
                "title": "No operational checklist items recorded",
                "severity": "warning",
                "status": "warning",
                "source": "deterministic",
                "explanation": "Safety, AV, and venue readiness checks have not been added.",
                "suggested_correction": "Add mandatory readiness items in the Checklist tab.",
            }
        )
    elif open_checklist:
        checks.append(
            {
                "rule_code": "CHK-002",
                "title": f"{len(open_checklist)} checklist item(s) still incomplete",
                "severity": "warning",
                "status": "warning",
                "source": "deterministic",
                "explanation": f"Next pending check: '{open_checklist[0].title}'.",
                "suggested_correction": "Complete and check off remaining readiness items before doors open.",
            }
        )

    has_failures = any(c["status"] == "failed" for c in checks)
    has_warnings = any(c["status"] == "warning" for c in checks)

    if not has_failures and not has_warnings:
        checks.append(
            {
                "rule_code": "ALL-PASS",
                "title": "All deterministic budget, capacity, schedule & readiness rules passed",
                "severity": "info",
                "status": "passed",
                "source": "deterministic",
                "explanation": (
                    f"Budget balanced (₹{total_planned:,} planned / ₹{total_actual:,} spent vs "
                    f"₹{event.allocated_budget:,} ceiling), no deadline/owner gaps, and checklist verified."
                ),
                "suggested_correction": "",
            }
        )
        return checks, "verified"

    return checks, ("failed" if has_failures else "needs_review")


def run_ai_qualitative_review(
    event: Event, settings: Settings
) -> list[dict[str, str]] | None:
    """
    Run optional AI qualitative risk review via Gemini ONLY when live API key is configured.
    Returns None in Demo Mode or on failure so deterministic results remain strictly separated.
    """
    if settings.is_demo_mode or not settings.gemini_api_key_configured:
        return None

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=20_000),
        )
        prompt = (
            "You are DEVIL'S ADVOCATE, an independent event operations auditor.\n"
            "Do NOT do arithmetic checks. Identify 2 concise qualitative operational risks, "
            "unrealistic assumptions, or missing requirements for this event:\n"
            f"Name: {event.name} ({event.event_type}), Date: {event.event_date}, "
            f"Time: {event.start_time}-{event.end_time}, Venue: {event.venue_name}, "
            f"Attendees: {event.expected_attendees}, Budget: INR {event.allocated_budget}, "
            f"Requirements: {event.special_requirements or 'None'}, "
            f"Tasks count: {len(event.tasks)}, Budget lines: {len(event.budget_items)}.\n"
            "Return strict JSON matching QualitativeReviewSchema."
        )
        resp = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=QualitativeReviewSchema,
                temperature=0.2,
            ),
        )
        parsed = QualitativeReviewSchema.model_validate_json((resp.text or "").strip())
        return [
            {
                "rule_code": f"AI-RISK-{idx + 1}",
                "title": item.title,
                "severity": "warning" if item.severity not in {"critical", "warning"} else item.severity,
                "status": "warning",
                "source": "ai_qualitative",
                "explanation": item.explanation,
                "suggested_correction": item.suggested_correction,
            }
            for idx, item in enumerate(parsed.risks[:3])
        ]
    except Exception:
        return None
