"""Dashboard aggregation and attention acknowledgement endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import AgentActivity, Event, Milestone, VerificationCheck
from app.schemas import (
    AgentActivitySchema,
    AttentionItemSchema,
    DashboardMetricsSchema,
    DashboardResponseSchema,
    EventSummarySchema,
    MilestoneSummarySchema,
    SystemStatusSchema,
)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def build_event_summary(event: Event) -> EventSummarySchema:
    actual_exp = sum(item.actual_amount for item in event.budget_items)
    pending_tasks = sum(1 for task in event.tasks if task.status != "completed")
    completed_tasks = sum(1 for task in event.tasks if task.status == "completed")
    critical_risks = sum(
        1
        for check in event.risks
        if check.status in {"failed", "warning"} and check.severity == "critical" and not check.acknowledged
    )
    return EventSummarySchema(
        id=event.id,
        code=event.code,
        name=event.name,
        event_type=event.event_type,
        event_date=event.event_date,
        start_time=event.start_time,
        end_time=event.end_time,
        venue_name=event.venue_name or event.location,
        location=event.location,
        allocated_budget=event.allocated_budget,
        actual_expenditure=actual_exp,
        expected_attendees=event.expected_attendees,
        venue_capacity=event.venue_capacity,
        status=event.status,
        verification_status=event.verification_status,
        pending_tasks=pending_tasks,
        completed_tasks=completed_tasks,
        critical_risks=critical_risks,
        is_demo_seed=event.is_demo_seed,
        created_at=event.created_at.isoformat() if event.created_at else "",
        updated_at=event.updated_at.isoformat() if event.updated_at else "",
    )


@router.get("", response_model=DashboardResponseSchema)
def get_dashboard(db: Session = Depends(get_db)) -> DashboardResponseSchema:
    settings = get_settings()
    events = (
        db.query(Event)
        .options(
            joinedload(Event.tasks),
            joinedload(Event.budget_items),
            joinedload(Event.risks),
        )
        .order_by(Event.event_date.asc())
        .all()
    )

    event_summaries = [build_event_summary(ev) for ev in events]
    active_events = sum(1 for ev in event_summaries if ev.status in {"active", "planning"})
    total_allocated = sum(ev.allocated_budget for ev in event_summaries)
    total_actual = sum(ev.actual_expenditure for ev in event_summaries)
    utilization_pct = round((total_actual / total_allocated * 100), 1) if total_allocated > 0 else 0.0
    pending_tasks = sum(ev.pending_tasks for ev in event_summaries)
    completed_tasks = sum(ev.completed_tasks for ev in event_summaries)
    verified_events = sum(1 for ev in event_summaries if ev.verification_status == "verified")

    checks = (
        db.query(VerificationCheck)
        .options(joinedload(VerificationCheck.event))
        .filter(VerificationCheck.status != "passed")
        .all()
    )
    severity_rank = {"critical": 0, "warning": 1, "info": 2}
    checks.sort(key=lambda c: (c.acknowledged, severity_rank.get(c.severity, 3), c.id))

    attention_queue = [
        AttentionItemSchema(
            id=c.id,
            event_id=c.event_id,
            event_code=c.event.code,
            event_name=c.event.name,
            rule_code=c.rule_code,
            title=c.title,
            severity=c.severity,
            status=c.status,
            source=c.source,
            explanation=c.explanation,
            suggested_correction=c.suggested_correction,
            acknowledged=c.acknowledged,
        )
        for c in checks
    ]

    critical_risks = sum(
        1 for item in attention_queue if item.severity == "critical" and not item.acknowledged
    )
    warning_risks = sum(
        1 for item in attention_queue if item.severity == "warning" and not item.acknowledged
    )

    milestones = (
        db.query(Milestone)
        .options(joinedload(Milestone.event))
        .order_by(Milestone.due_date.asc(), Milestone.time_label.asc())
        .limit(8)
        .all()
    )
    milestone_items = [
        MilestoneSummarySchema(
            id=m.id,
            event_id=m.event_id,
            event_code=m.event.code,
            event_name=m.event.name,
            title=m.title,
            due_date=m.due_date,
            time_label=m.time_label,
            owner_role=m.owner_role,
            status=m.status,
        )
        for m in milestones
    ]

    activities = (
        db.query(AgentActivity)
        .options(joinedload(AgentActivity.event))
        .order_by(AgentActivity.id.desc())
        .limit(8)
        .all()
    )
    activity_items = [
        AgentActivitySchema(
            id=a.id,
            event_id=a.event_id,
            event_code=a.event.code,
            agent_name=a.agent_name,
            action_summary=a.action_summary,
            detail=a.detail,
            created_at=a.created_at.isoformat(),
        )
        for a in activities
    ]

    return DashboardResponseSchema(
        system=SystemStatusSchema(
            demo_mode=settings.is_demo_mode,
            provider_label=settings.active_provider_label,
            database_engine="SQLite (Persistent)",
            active_phase="Phase 3A — Event Creation & Persistence",
        ),
        metrics=DashboardMetricsSchema(
            active_events=active_events,
            total_allocated_budget=total_allocated,
            actual_expenditure=total_actual,
            budget_utilization_pct=utilization_pct,
            pending_tasks=pending_tasks,
            completed_tasks=completed_tasks,
            critical_risks=critical_risks,
            warning_risks=warning_risks,
            verified_events=verified_events,
        ),
        attention_queue=attention_queue,
        events=event_summaries,
        upcoming_milestones=milestone_items,
        recent_agent_activity=activity_items,
    )


@router.post("/checks/{check_id}/acknowledge", response_model=AttentionItemSchema)
def toggle_acknowledge_check(
    check_id: int, db: Session = Depends(get_db)
) -> AttentionItemSchema:
    check = (
        db.query(VerificationCheck)
        .options(joinedload(VerificationCheck.event))
        .filter(VerificationCheck.id == check_id)
        .first()
    )
    if check is None:
        raise HTTPException(status_code=404, detail="Verification check not found")

    check.acknowledged = not check.acknowledged
    db.commit()
    db.refresh(check)

    return AttentionItemSchema(
        id=check.id,
        event_id=check.event_id,
        event_code=check.event.code,
        event_name=check.event.name,
        rule_code=check.rule_code,
        title=check.title,
        severity=check.severity,
        status=check.status,
        source=check.source,
        explanation=check.explanation,
        suggested_correction=check.suggested_correction,
        acknowledged=check.acknowledged,
    )


@router.get("/activity", response_model=list[AgentActivitySchema])
def list_all_activity(
    event_id: int | None = None,
    agent_name: str | None = None,
    db: Session = Depends(get_db),
) -> list[AgentActivitySchema]:
    query = db.query(AgentActivity).options(joinedload(AgentActivity.event))
    if event_id is not None:
        query = query.filter(AgentActivity.event_id == event_id)
    if agent_name:
        query = query.filter(AgentActivity.agent_name == agent_name)
    rows = query.order_by(AgentActivity.id.desc()).limit(100).all()
    return [
        AgentActivitySchema(
            id=a.id,
            event_id=a.event_id,
            event_code=a.event.code,
            agent_name=a.agent_name,
            action_summary=a.action_summary,
            detail=a.detail,
            created_at=a.created_at.isoformat(),
        )
        for a in rows
    ]


@router.get("/verification", response_model=list[AttentionItemSchema])
def list_all_verification_checks(
    event_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[AttentionItemSchema]:
    query = db.query(VerificationCheck).options(joinedload(VerificationCheck.event))
    if event_id is not None:
        query = query.filter(VerificationCheck.event_id == event_id)
    rows = query.order_by(VerificationCheck.id.desc()).all()
    return [
        AttentionItemSchema(
            id=c.id,
            event_id=c.event_id,
            event_code=c.event.code,
            event_name=c.event.name,
            rule_code=c.rule_code,
            title=c.title,
            severity=c.severity,
            status=c.status,
            source=c.source,
            explanation=c.explanation,
            suggested_correction=c.suggested_correction,
            acknowledged=c.acknowledged,
        )
        for c in rows
    ]
