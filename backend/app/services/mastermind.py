"""AGENT 1 — MASTERMIND: Structured event planning via Google Gemini or explicit Demo Mode."""

from datetime import date, timedelta
import json
from pydantic import ValidationError

from app.config import Settings
from app.models import Event
from app.schemas import MastermindPlanSchema


class MastermindGenerationError(Exception):
    """Raised when live Gemini generation fails or returns invalid structured output."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _build_prompt(event: Event) -> str:
    capacity_label = (
        str(event.venue_capacity) if event.venue_capacity is not None else "Not specified"
    )
    return (
        "You are MASTERMIND, an expert event operations planner for campus and production events.\n"
        "Generate a practical, structured production plan as strict JSON.\n\n"
        f"Event Name: {event.name}\n"
        f"Event Type: {event.event_type}\n"
        f"Date: {event.event_date}\n"
        f"Time Window: {event.start_time} to {event.end_time}\n"
        f"Venue: {event.venue_name} ({event.location})\n"
        f"Expected Attendees: {event.expected_attendees}\n"
        f"Venue Capacity: {capacity_label}\n"
        f"Total Allocated Budget (INR): {event.allocated_budget}\n"
        f"Description: {event.description or 'N/A'}\n"
        f"Special Requirements: {event.special_requirements or 'None'}\n"
        f"Additional Notes: {event.additional_notes or 'None'}\n\n"
        "Requirements:\n"
        "- Provide a concise event_strategy.\n"
        "- Provide 5 to 7 concrete tasks with title, description, priority (low|medium|high|critical), "
        "deadline (YYYY-MM-DD before or on event date), and owner_role.\n"
        "- Provide 4 to 5 budget_allocations in INR whose planned_amount sum does NOT exceed Total Allocated Budget.\n"
        "- Provide 3 to 4 preparation_timeline milestones.\n"
        "- Provide 2 to 4 potential_risks with severity (low|medium|high|critical) and mitigation.\n"
    )


def build_demo_mastermind_plan(event: Event) -> MastermindPlanSchema:
    """Deterministic sample plan used only when Gemini API key is missing or Demo Mode is selected."""
    try:
        ev_date = date.fromisoformat(event.event_date)
    except ValueError:
        ev_date = date(2026, 12, 20)

    d_minus_7 = (ev_date - timedelta(days=7)).isoformat()
    d_minus_3 = (ev_date - timedelta(days=3)).isoformat()
    d_minus_1 = (ev_date - timedelta(days=1)).isoformat()

    total = max(event.allocated_budget, 1000)
    stage_av = round(total * 0.35)
    logistics = round(total * 0.25)
    hospitality = round(total * 0.20)
    safety = round(total * 0.10)
    contingency = total - (stage_av + logistics + hospitality + safety)

    return MastermindPlanSchema(
        event_strategy=(
            f"Execute {event.name} ({event.event_type}) at {event.venue_name} with phased vendor "
            f"lock-in by {d_minus_3}, full technical rehearsal on {d_minus_1}, and a "
            f"{round(contingency / total * 100)}% contingency buffer preserved inside the ₹{total:,} ceiling."
        ),
        tasks=[
            {
                "title": f"Confirm {event.venue_name} floor plan & egress clearance",
                "description": f"Verify seating/standing layout for {event.expected_attendees} attendees.",
                "priority": "critical",
                "deadline": d_minus_7,
                "owner_role": "Venue Operations Lead",
            },
            {
                "title": "Lock AV, lighting & power backup vendor SLA",
                "description": "Finalize soundcheck schedule and 3-phase power requirements.",
                "priority": "high",
                "deadline": d_minus_7,
                "owner_role": "Technical Director",
            },
            {
                "title": "Publish volunteer roster & shift handover brief",
                "description": "Assign check-in desk, backstage runner, and crowd marshal shifts.",
                "priority": "high",
                "deadline": d_minus_3,
                "owner_role": "Floor Coordinator",
            },
            {
                "title": "Conduct full run-of-show & AV cue rehearsal",
                "description": f"Walk through {event.start_time}–{event.end_time} cues on-site.",
                "priority": "medium",
                "deadline": d_minus_1,
                "owner_role": "Stage Manager",
            },
            {
                "title": "Finalise medical, security & emergency contact sheet",
                "description": "Distribute laminated emergency escalation cards to all leads.",
                "priority": "medium",
                "deadline": d_minus_1,
                "owner_role": "Safety Marshal",
            },
        ],
        budget_allocations=[
            {
                "category": "Venue, Stage & AV Rig",
                "description": "Sound system, microphones, lighting, and power distribution",
                "planned_amount": stage_av,
            },
            {
                "category": "Operations & Logistics",
                "description": "Signage, barricading, badges, and setup crew",
                "planned_amount": logistics,
            },
            {
                "category": "Hospitality & Refreshments",
                "description": f"Catering and water stations for ~{event.expected_attendees} guests/crew",
                "planned_amount": hospitality,
            },
            {
                "category": "Safety & Compliance",
                "description": "First-aid kit, marshals, and campus clearances",
                "planned_amount": safety,
            },
            {
                "category": "Contingency Reserve",
                "description": "Unallocated reserve held for last-minute variances",
                "planned_amount": contingency,
            },
        ],
        preparation_timeline=[
            {
                "phase_label": "Vendor & Venue Lock",
                "timeframe": d_minus_7,
                "milestone": "All primary vendor quotes and venue layout approved",
            },
            {
                "phase_label": "Crew & Logistics Readiness",
                "timeframe": d_minus_3,
                "milestone": "Volunteer shifts assigned and equipment manifest verified",
            },
            {
                "phase_label": "Site Rehearsal & Load-In",
                "timeframe": d_minus_1,
                "milestone": "AV line check, safety walk, and run-of-show freeze",
            },
            {
                "phase_label": "Show Day Execution",
                "timeframe": f"{event.event_date} ({event.start_time}–{event.end_time})",
                "milestone": "Doors open, live cue execution, and post-event strike",
            },
        ],
        potential_risks=[
            {
                "title": "Check-in queue congestion before start time",
                "severity": "medium",
                "mitigation": "Open registration desks 45 minutes early with dual QR scan lanes.",
            },
            {
                "title": "Unplanned AV or power variance on show day",
                "severity": "high",
                "mitigation": "Test backup power changeover 2 hours before doors open and retain contingency reserve.",
            },
        ],
    )


def generate_mastermind_plan(
    event: Event, settings: Settings, force_demo: bool = False
) -> tuple[MastermindPlanSchema, str, str]:
    """
    Generate a proposed plan using Google Gemini if configured, or explicit Demo Mode.
    Returns (plan, source, model_name).
    """
    if force_demo or not settings.gemini_api_key_configured or settings.llm_provider == "demo":
        return build_demo_mastermind_plan(event), "demo", "deterministic-demo"

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise MastermindGenerationError(
            "Google GenAI SDK is not installed on the backend.", status_code=500
        ) from exc

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=30_000),
    )

    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=_build_prompt(event),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=MastermindPlanSchema,
                temperature=0.3,
            ),
        )
    except Exception as exc:
        err_text = str(exc)
        # Ensure API key is never leaked in error text
        if settings.gemini_api_key and settings.gemini_api_key in err_text:
            err_text = err_text.replace(settings.gemini_api_key, "[REDACTED]")
        raise MastermindGenerationError(
            f"Gemini API request failed ({settings.gemini_model}): {err_text}",
            status_code=502,
        ) from exc

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise MastermindGenerationError(
            "Gemini API returned an empty response.", status_code=502
        )

    try:
        plan = MastermindPlanSchema.model_validate_json(raw_text)
    except (ValidationError, json.JSONDecodeError) as exc:
        raise MastermindGenerationError(
            f"Gemini returned invalid structured JSON: {exc}", status_code=502
        ) from exc

    return plan, "gemini", settings.gemini_model
