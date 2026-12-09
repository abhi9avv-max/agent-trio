"""Event creation, listing, and detail endpoints."""

import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import (
    AgentActivity,
    BudgetItem,
    ChangeProposal,
    ChecklistItem,
    Event,
    ProposedPlan,
    Task,
    VerificationCheck,
    utcnow,
)
from app.routers.dashboard import build_event_summary
from app.schemas import (
    AgentActivitySchema,
    AttentionItemSchema,
    BudgetItemCreateSchema,
    BudgetItemSchema,
    ChangeImpactDataSchema,
    ChangeProposalSchema,
    ChangeSimulateRequest,
    ChecklistItemCreateSchema,
    ChecklistItemSchema,
    ChecklistItemUpdateSchema,
    EventCreateSchema,
    EventDetailSchema,
    EventSummarySchema,
    MastermindApprovalResponseSchema,
    MastermindGenerateRequest,
    MastermindPlanSchema,
    MilestoneSummarySchema,
    ProposedPlanSchema,
    TaskCreateSchema,
    TaskSchema,
    TaskUpdateSchema,
    VerificationRunResponseSchema,
)
from app.services.change_impact import simulate_change_impact
from app.services.mastermind import MastermindGenerationError, generate_mastermind_plan
from app.services.verification import (
    run_ai_qualitative_review,
    run_deterministic_verification,
)

router = APIRouter(prefix="/api/events", tags=["events"])


def _generate_event_code(db: Session, event_type: str) -> str:
    """Generate a unique human-readable production code such as FEST-202 or EVT-101."""
    upper_type = event_type.upper()
    if "FEST" in upper_type or "CULTURAL" in upper_type or "CONCERT" in upper_type:
        prefix = "FEST"
    elif "HACK" in upper_type:
        prefix = "HACK"
    elif "WORKSHOP" in upper_type or "SEMINAR" in upper_type:
        prefix = "WORK"
    else:
        prefix = "EVT"

    existing_codes = [row[0] for row in db.query(Event.code).all()]
    max_num = 100
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
    for code in existing_codes:
        match = pattern.match(code)
        if match:
            max_num = max(max_num, int(match.group(1)))

    candidate_num = max_num + 1
    while f"{prefix}-{candidate_num}" in existing_codes:
        candidate_num += 1
    return f"{prefix}-{candidate_num}"


def build_event_detail(event: Event) -> EventDetailSchema:
    return EventDetailSchema(
        summary=build_event_summary(event),
        description=event.description,
        special_requirements=event.special_requirements,
        additional_notes=event.additional_notes,
        tasks=[
            TaskSchema(
                id=t.id,
                title=t.title,
                owner=t.owner,
                category=t.category,
                due_at=t.due_at,
                status=t.status,
                priority=t.priority,
                dependency_label=t.dependency_label,
            )
            for t in event.tasks
        ],
        budget_items=[
            BudgetItemSchema(
                id=b.id,
                category=b.category,
                planned_amount=b.planned_amount,
                actual_amount=b.actual_amount,
                vendor=b.vendor,
                notes=b.notes,
            )
            for b in event.budget_items
        ],
        milestones=[
            MilestoneSummarySchema(
                id=m.id,
                event_id=event.id,
                event_code=event.code,
                event_name=event.name,
                title=m.title,
                due_date=m.due_date,
                time_label=m.time_label,
                owner_role=m.owner_role,
                status=m.status,
            )
            for m in sorted(event.milestones, key=lambda x: (x.due_date, x.time_label))
        ],
        checks=[
            AttentionItemSchema(
                id=c.id,
                event_id=event.id,
                event_code=event.code,
                event_name=event.name,
                rule_code=c.rule_code,
                title=c.title,
                severity=c.severity,
                status=c.status,
                source=c.source,
                explanation=c.explanation,
                suggested_correction=c.suggested_correction,
                acknowledged=c.acknowledged,
            )
            for c in event.risks
        ],
        agent_activity=[
            AgentActivitySchema(
                id=a.id,
                event_id=event.id,
                event_code=event.code,
                agent_name=a.agent_name,
                action_summary=a.action_summary,
                detail=a.detail,
                created_at=a.created_at.isoformat(),
            )
            for a in sorted(event.agent_logs, key=lambda x: x.id, reverse=True)
        ],
        checklist_items=[
            ChecklistItemSchema(
                id=item.id,
                title=item.title,
                is_completed=item.is_completed,
            )
            for item in event.checklist_items
        ],
    )


@router.get("", response_model=list[EventSummarySchema])
def list_events(db: Session = Depends(get_db)) -> list[EventSummarySchema]:
    events = (
        db.query(Event)
        .options(
            joinedload(Event.tasks),
            joinedload(Event.budget_items),
            joinedload(Event.risks),
        )
        .order_by(Event.event_date.asc(), Event.id.desc())
        .all()
    )
    return [build_event_summary(ev) for ev in events]


@router.post("", response_model=EventDetailSchema, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventCreateSchema, db: Session = Depends(get_db)) -> EventDetailSchema:
    event = Event(
        code=_generate_event_code(db, payload.event_type),
        name=payload.name,
        event_type=payload.event_type,
        description=payload.description,
        event_date=payload.event_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        venue_name=payload.venue_name,
        location=payload.location,
        expected_attendees=payload.expected_attendees,
        venue_capacity=payload.venue_capacity,
        allocated_budget=payload.allocated_budget,
        special_requirements=payload.special_requirements,
        additional_notes=payload.additional_notes,
        status="planning",
        verification_status="needs_review",
        is_demo_seed=False,
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    return build_event_detail(event)


@router.get("/{event_id}", response_model=EventDetailSchema)
def get_event_detail(event_id: int, db: Session = Depends(get_db)) -> EventDetailSchema:
    event = (
        db.query(Event)
        .options(
            joinedload(Event.tasks),
            joinedload(Event.budget_items),
            joinedload(Event.milestones),
            joinedload(Event.risks),
            joinedload(Event.agent_logs),
            joinedload(Event.checklist_items),
        )
        .filter(Event.id == event_id)
        .first()
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    return build_event_detail(event)


def _get_event_or_404(db: Session, event_id: int) -> Event:
    event = db.query(Event).filter(Event.id == event_id).first()
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@router.post("/{event_id}/tasks", response_model=TaskSchema, status_code=status.HTTP_201_CREATED)
def create_task(
    event_id: int, payload: TaskCreateSchema, db: Session = Depends(get_db)
) -> TaskSchema:
    _get_event_or_404(db, event_id)
    task = Task(
        event_id=event_id,
        title=payload.title,
        owner=payload.owner or "Unassigned",
        due_at=payload.due_at,
        status=payload.status,
        priority=payload.priority,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return TaskSchema(
        id=task.id,
        title=task.title,
        owner=task.owner,
        category=task.category,
        due_at=task.due_at,
        status=task.status,
        priority=task.priority,
        dependency_label=task.dependency_label,
    )


@router.patch("/{event_id}/tasks/{task_id}", response_model=TaskSchema)
def update_task(
    event_id: int,
    task_id: int,
    payload: TaskUpdateSchema,
    db: Session = Depends(get_db),
) -> TaskSchema:
    task = db.query(Task).filter(Task.id == task_id, Task.event_id == event_id).first()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    if payload.title is not None:
        task.title = payload.title
    if payload.owner is not None:
        task.owner = payload.owner or "Unassigned"
    if payload.due_at is not None:
        task.due_at = payload.due_at
    if payload.status is not None:
        task.status = payload.status
    if payload.priority is not None:
        task.priority = payload.priority

    db.commit()
    db.refresh(task)
    return TaskSchema(
        id=task.id,
        title=task.title,
        owner=task.owner,
        category=task.category,
        due_at=task.due_at,
        status=task.status,
        priority=task.priority,
        dependency_label=task.dependency_label,
    )


@router.delete("/{event_id}/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(event_id: int, task_id: int, db: Session = Depends(get_db)) -> None:
    task = db.query(Task).filter(Task.id == task_id, Task.event_id == event_id).first()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()


@router.post("/{event_id}/budget", response_model=BudgetItemSchema, status_code=status.HTTP_201_CREATED)
def create_budget_item(
    event_id: int, payload: BudgetItemCreateSchema, db: Session = Depends(get_db)
) -> BudgetItemSchema:
    _get_event_or_404(db, event_id)
    item = BudgetItem(
        event_id=event_id,
        category=payload.category,
        planned_amount=payload.planned_amount,
        actual_amount=payload.actual_amount,
        vendor="Logged Entry",
        notes=payload.description,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return BudgetItemSchema(
        id=item.id,
        category=item.category,
        planned_amount=item.planned_amount,
        actual_amount=item.actual_amount,
        vendor=item.vendor,
        notes=item.notes,
    )


@router.delete("/{event_id}/budget/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget_item(event_id: int, item_id: int, db: Session = Depends(get_db)) -> None:
    item = (
        db.query(BudgetItem)
        .filter(BudgetItem.id == item_id, BudgetItem.event_id == event_id)
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Budget item not found")
    db.delete(item)
    db.commit()


def _serialize_proposed_plan(record: ProposedPlan) -> ProposedPlanSchema:
    plan_data = MastermindPlanSchema.model_validate_json(record.plan_json)
    return ProposedPlanSchema(
        id=record.id,
        event_id=record.event_id,
        status=record.status,
        source=record.source,
        model_name=record.model_name,
        is_demo=record.source == "demo",
        plan=plan_data,
        created_at=record.created_at.isoformat() if record.created_at else "",
        approved_at=record.approved_at.isoformat() if record.approved_at else None,
    )


@router.get("/{event_id}/mastermind/plans", response_model=list[ProposedPlanSchema])
def list_mastermind_plans(
    event_id: int, db: Session = Depends(get_db)
) -> list[ProposedPlanSchema]:
    _get_event_or_404(db, event_id)
    records = (
        db.query(ProposedPlan)
        .filter(ProposedPlan.event_id == event_id)
        .order_by(ProposedPlan.id.desc())
        .all()
    )
    return [_serialize_proposed_plan(r) for r in records]


@router.post(
    "/{event_id}/mastermind/generate",
    response_model=ProposedPlanSchema,
    status_code=status.HTTP_201_CREATED,
)
def generate_event_plan(
    event_id: int,
    payload: MastermindGenerateRequest | None = None,
    db: Session = Depends(get_db),
) -> ProposedPlanSchema:
    event = _get_event_or_404(db, event_id)
    settings = get_settings()
    force_demo = payload.force_demo if payload else False

    try:
        plan, source, model_name = generate_mastermind_plan(
            event, settings, force_demo=force_demo
        )
    except MastermindGenerationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    record = ProposedPlan(
        event_id=event.id,
        status="pending",
        source=source,
        model_name=model_name,
        plan_json=plan.model_dump_json(),
    )
    db.add(record)
    db.add(
        AgentActivity(
            event_id=event.id,
            agent_name="Mastermind",
            action_summary=(
                f"Generated proposed plan ({len(plan.tasks)} tasks, "
                f"{len(plan.budget_allocations)} budget categories)"
            ),
            detail=f"Source: {source} ({model_name}). Awaiting organiser approval.",
        )
    )
    db.commit()
    db.refresh(record)
    return _serialize_proposed_plan(record)


@router.post(
    "/{event_id}/mastermind/plans/{plan_id}/approve",
    response_model=MastermindApprovalResponseSchema,
)
def approve_mastermind_plan(
    event_id: int, plan_id: int, db: Session = Depends(get_db)
) -> MastermindApprovalResponseSchema:
    _get_event_or_404(db, event_id)
    record = (
        db.query(ProposedPlan)
        .filter(ProposedPlan.id == plan_id, ProposedPlan.event_id == event_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Proposed plan not found")

    if record.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This proposed plan has already been approved.",
        )

    plan = MastermindPlanSchema.model_validate_json(record.plan_json)

    for t in plan.tasks:
        db.add(
            Task(
                event_id=event_id,
                title=t.title,
                owner=t.owner_role,
                category="Mastermind Plan",
                due_at=t.deadline,
                status="todo",
                priority=t.priority,
            )
        )

    for b in plan.budget_allocations:
        db.add(
            BudgetItem(
                event_id=event_id,
                category=b.category,
                planned_amount=b.planned_amount,
                actual_amount=0,
                vendor="Mastermind Proposal",
                notes=b.description,
            )
        )

    record.status = "approved"
    record.approved_at = utcnow()
    db.add(
        AgentActivity(
            event_id=event_id,
            agent_name="Mastermind",
            action_summary=(
                f"Organiser approved plan #{record.id}: inserted {len(plan.tasks)} tasks "
                f"and {len(plan.budget_allocations)} budget allocations"
            ),
            detail=f"Committed from {record.source} ({record.model_name}).",
        )
    )
    db.commit()
    db.refresh(record)

    return MastermindApprovalResponseSchema(
        plan=_serialize_proposed_plan(record),
        tasks_added=len(plan.tasks),
        budget_items_added=len(plan.budget_allocations),
    )


def _persist_verification_run(
    event: Event, db: Session, include_ai: bool = True
) -> tuple[list[VerificationCheck], bool]:
    """Run deterministic Devil's Advocate rules (+ optional live Gemini qualitative review)."""
    settings = get_settings()
    det_checks, new_status = run_deterministic_verification(event)
    ai_checks = run_ai_qualitative_review(event, settings) if include_ai else None

    db.query(VerificationCheck).filter(VerificationCheck.event_id == event.id).delete()
    all_raw = det_checks + (ai_checks or [])
    created_rows: list[VerificationCheck] = []
    for item in all_raw:
        row = VerificationCheck(
            event_id=event.id,
            rule_code=item["rule_code"],
            title=item["title"],
            severity=item["severity"],
            status=item["status"],
            source=item["source"],
            explanation=item["explanation"],
            suggested_correction=item.get("suggested_correction", ""),
            acknowledged=(item["status"] == "passed"),
        )
        db.add(row)
        created_rows.append(row)

    event.verification_status = new_status
    return created_rows, ai_checks is not None


@router.post("/{event_id}/verify", response_model=VerificationRunResponseSchema)
def verify_event(event_id: int, db: Session = Depends(get_db)) -> VerificationRunResponseSchema:
    event = (
        db.query(Event)
        .options(
            joinedload(Event.tasks),
            joinedload(Event.budget_items),
            joinedload(Event.milestones),
            joinedload(Event.checklist_items),
        )
        .filter(Event.id == event_id)
        .first()
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    rows, ai_ran = _persist_verification_run(event, db, include_ai=True)
    passed_count = sum(1 for r in rows if r.status == "passed")
    failed_count = sum(1 for r in rows if r.status == "failed")
    warning_count = sum(1 for r in rows if r.status == "warning")

    db.add(
        AgentActivity(
            event_id=event.id,
            agent_name="Devil's Advocate",
            action_summary=(
                f"Independent verification completed: {failed_count} failed, "
                f"{warning_count} warnings ({event.verification_status.upper()})"
            ),
            detail=(
                "Deterministic Python rule engine + Gemini qualitative review."
                if ai_ran
                else "Deterministic Python rule engine only (Demo/Offline mode)."
            ),
        )
    )
    db.commit()
    for r in rows:
        db.refresh(r)

    return VerificationRunResponseSchema(
        event_id=event.id,
        verification_status=event.verification_status,
        passed_count=passed_count,
        failed_count=failed_count,
        warning_count=warning_count,
        ai_review_ran=ai_ran,
        checks=[
            AttentionItemSchema(
                id=c.id,
                event_id=event.id,
                event_code=event.code,
                event_name=event.name,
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
        ],
    )


def _serialize_change_proposal(record: ChangeProposal) -> ChangeProposalSchema:
    data = ChangeImpactDataSchema.model_validate_json(record.summary_json)
    return ChangeProposalSchema(
        id=record.id,
        event_id=record.event_id,
        status=record.status,
        data=data,
        created_at=record.created_at.isoformat() if record.created_at else "",
        approved_at=record.approved_at.isoformat() if record.approved_at else None,
    )


@router.get("/{event_id}/impact/proposals", response_model=list[ChangeProposalSchema])
def list_change_proposals(
    event_id: int, db: Session = Depends(get_db)
) -> list[ChangeProposalSchema]:
    _get_event_or_404(db, event_id)
    records = (
        db.query(ChangeProposal)
        .filter(ChangeProposal.event_id == event_id)
        .order_by(ChangeProposal.id.desc())
        .all()
    )
    return [_serialize_change_proposal(r) for r in records]


@router.post(
    "/{event_id}/impact/simulate",
    response_model=ChangeProposalSchema,
    status_code=status.HTTP_201_CREATED,
)
def simulate_event_change(
    event_id: int,
    payload: ChangeSimulateRequest,
    db: Session = Depends(get_db),
) -> ChangeProposalSchema:
    event = (
        db.query(Event)
        .options(joinedload(Event.tasks), joinedload(Event.budget_items))
        .filter(Event.id == event_id)
        .first()
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    if payload.budget_item_id is not None and not any(
        b.id == payload.budget_item_id for b in event.budget_items
    ):
        raise HTTPException(status_code=404, detail="Budget item not found for this event")

    impact = simulate_change_impact(event, payload)
    record = ChangeProposal(
        event_id=event.id,
        status="pending",
        summary_json=impact.model_dump_json(),
    )
    db.add(record)
    db.add(
        AgentActivity(
            event_id=event.id,
            agent_name="Workhorse",
            action_summary="Simulated Change Impact proposal (awaiting organiser approval)",
            detail=impact.impact_summary,
        )
    )
    db.commit()
    db.refresh(record)
    return _serialize_change_proposal(record)


@router.post(
    "/{event_id}/impact/{proposal_id}/approve",
    response_model=ChangeProposalSchema,
)
def approve_change_proposal(
    event_id: int, proposal_id: int, db: Session = Depends(get_db)
) -> ChangeProposalSchema:
    event = (
        db.query(Event)
        .options(
            joinedload(Event.tasks),
            joinedload(Event.budget_items),
            joinedload(Event.milestones),
            joinedload(Event.checklist_items),
        )
        .filter(Event.id == event_id)
        .first()
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    record = (
        db.query(ChangeProposal)
        .filter(ChangeProposal.id == proposal_id, ChangeProposal.event_id == event_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Change proposal not found")

    if record.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This change proposal has already been approved.",
        )

    impact = ChangeImpactDataSchema.model_validate_json(record.summary_json)

    event.allocated_budget = impact.after_budget
    event.expected_attendees = impact.after_attendees

    if impact.cost_delta != 0:
        if impact.budget_item_id is not None:
            target = next(
                (b for b in event.budget_items if b.id == impact.budget_item_id), None
            )
            if target is not None:
                target.planned_amount = max(0, target.planned_amount + impact.cost_delta)
                if impact.reason:
                    target.notes = (
                        f"{target.notes} · Change approved: {impact.reason}".strip(" ·")
                    )
        else:
            new_item = BudgetItem(
                event_id=event.id,
                category=impact.target_category or "Change Impact Adjustment",
                planned_amount=max(0, impact.cost_delta),
                actual_amount=0,
                vendor="Change Impact Engine",
                notes=impact.reason or "Approved scope/cost revision",
            )
            db.add(new_item)
            db.flush()
            event.budget_items.append(new_item)

    record.status = "approved"
    record.approved_at = utcnow()

    # Re-run deterministic verification on updated state
    _persist_verification_run(event, db, include_ai=False)

    db.add(
        AgentActivity(
            event_id=event.id,
            agent_name="Workhorse",
            action_summary=f"Approved Change Proposal #{record.id} and updated budget/attendees",
            detail=impact.impact_summary,
        )
    )
    db.commit()
    db.refresh(record)
    return _serialize_change_proposal(record)


@router.post(
    "/{event_id}/checklist",
    response_model=ChecklistItemSchema,
    status_code=status.HTTP_201_CREATED,
)
def create_checklist_item(
    event_id: int, payload: ChecklistItemCreateSchema, db: Session = Depends(get_db)
) -> ChecklistItemSchema:
    _get_event_or_404(db, event_id)
    item = ChecklistItem(event_id=event_id, title=payload.title, is_completed=False)
    db.add(item)
    db.commit()
    db.refresh(item)
    return ChecklistItemSchema(id=item.id, title=item.title, is_completed=item.is_completed)


@router.patch("/{event_id}/checklist/{item_id}", response_model=ChecklistItemSchema)
def update_checklist_item(
    event_id: int,
    item_id: int,
    payload: ChecklistItemUpdateSchema,
    db: Session = Depends(get_db),
) -> ChecklistItemSchema:
    item = (
        db.query(ChecklistItem)
        .filter(ChecklistItem.id == item_id, ChecklistItem.event_id == event_id)
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Checklist item not found")
    item.is_completed = payload.is_completed
    db.commit()
    db.refresh(item)
    return ChecklistItemSchema(id=item.id, title=item.title, is_completed=item.is_completed)


@router.delete("/{event_id}/checklist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_checklist_item(
    event_id: int, item_id: int, db: Session = Depends(get_db)
) -> None:
    item = (
        db.query(ChecklistItem)
        .filter(ChecklistItem.id == item_id, ChecklistItem.event_id == event_id)
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Checklist item not found")
    db.delete(item)
    db.commit()


def _serialize_proposed_plan(record: ProposedPlan) -> ProposedPlanSchema:
    plan_data = MastermindPlanSchema.model_validate_json(record.plan_json)
    return ProposedPlanSchema(
        id=record.id,
        event_id=record.event_id,
        status=record.status,
        source=record.source,
        model_name=record.model_name,
        is_demo=record.source == "demo",
        plan=plan_data,
        created_at=record.created_at.isoformat() if record.created_at else "",
        approved_at=record.approved_at.isoformat() if record.approved_at else None,
    )


@router.get("/{event_id}/mastermind/plans", response_model=list[ProposedPlanSchema])
def list_mastermind_plans(
    event_id: int, db: Session = Depends(get_db)
) -> list[ProposedPlanSchema]:
    _get_event_or_404(db, event_id)
    records = (
        db.query(ProposedPlan)
        .filter(ProposedPlan.event_id == event_id)
        .order_by(ProposedPlan.id.desc())
        .all()
    )
    return [_serialize_proposed_plan(r) for r in records]


@router.post(
    "/{event_id}/mastermind/generate",
    response_model=ProposedPlanSchema,
    status_code=status.HTTP_201_CREATED,
)
def generate_event_plan(
    event_id: int,
    payload: MastermindGenerateRequest | None = None,
    db: Session = Depends(get_db),
) -> ProposedPlanSchema:
    event = _get_event_or_404(db, event_id)
    settings = get_settings()
    force_demo = payload.force_demo if payload else False

    try:
        plan, source, model_name = generate_mastermind_plan(
            event, settings, force_demo=force_demo
        )
    except MastermindGenerationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    record = ProposedPlan(
        event_id=event.id,
        status="pending",
        source=source,
        model_name=model_name,
        plan_json=plan.model_dump_json(),
    )
    db.add(record)
    db.add(
        AgentActivity(
            event_id=event.id,
            agent_name="Mastermind",
            action_summary=(
                f"Generated proposed plan ({len(plan.tasks)} tasks, "
                f"{len(plan.budget_allocations)} budget categories)"
            ),
            detail=f"Source: {source} ({model_name}). Awaiting organiser approval.",
        )
    )
    db.commit()
    db.refresh(record)
    return _serialize_proposed_plan(record)


@router.post(
    "/{event_id}/mastermind/plans/{plan_id}/approve",
    response_model=MastermindApprovalResponseSchema,
)
def approve_mastermind_plan(
    event_id: int, plan_id: int, db: Session = Depends(get_db)
) -> MastermindApprovalResponseSchema:
    _get_event_or_404(db, event_id)
    record = (
        db.query(ProposedPlan)
        .filter(ProposedPlan.id == plan_id, ProposedPlan.event_id == event_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Proposed plan not found")

    if record.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This proposed plan has already been approved.",
        )

    plan = MastermindPlanSchema.model_validate_json(record.plan_json)

    for t in plan.tasks:
        db.add(
            Task(
                event_id=event_id,
                title=t.title,
                owner=t.owner_role,
                category="Mastermind Plan",
                due_at=t.deadline,
                status="todo",
                priority=t.priority,
            )
        )

    for b in plan.budget_allocations:
        db.add(
            BudgetItem(
                event_id=event_id,
                category=b.category,
                planned_amount=b.planned_amount,
                actual_amount=0,
                vendor="Mastermind Proposal",
                notes=b.description,
            )
        )

    record.status = "approved"
    record.approved_at = utcnow()
    db.add(
        AgentActivity(
            event_id=event_id,
            agent_name="Mastermind",
            action_summary=(
                f"Organiser approved plan #{record.id}: inserted {len(plan.tasks)} tasks "
                f"and {len(plan.budget_allocations)} budget allocations"
            ),
            detail=f"Committed from {record.source} ({record.model_name}).",
        )
    )
    db.commit()
    db.refresh(record)

    return MastermindApprovalResponseSchema(
        plan=_serialize_proposed_plan(record),
        tasks_added=len(plan.tasks),
        budget_items_added=len(plan.budget_allocations),
    )


def _persist_verification_run(
    event: Event, db: Session, include_ai: bool = True
) -> tuple[list[VerificationCheck], bool]:
    """Run deterministic Devil's Advocate rules (+ optional live Gemini qualitative review)."""
    settings = get_settings()
    det_checks, new_status = run_deterministic_verification(event)
    ai_checks = run_ai_qualitative_review(event, settings) if include_ai else None

    db.query(VerificationCheck).filter(VerificationCheck.event_id == event.id).delete()
    all_raw = det_checks + (ai_checks or [])
    created_rows: list[VerificationCheck] = []
    for item in all_raw:
        row = VerificationCheck(
            event_id=event.id,
            rule_code=item["rule_code"],
            title=item["title"],
            severity=item["severity"],
            status=item["status"],
            source=item["source"],
            explanation=item["explanation"],
            suggested_correction=item.get("suggested_correction", ""),
            acknowledged=(item["status"] == "passed"),
        )
        db.add(row)
        created_rows.append(row)

    event.verification_status = new_status
    return created_rows, ai_checks is not None


@router.post("/{event_id}/verify", response_model=VerificationRunResponseSchema)
def verify_event(event_id: int, db: Session = Depends(get_db)) -> VerificationRunResponseSchema:
    event = (
        db.query(Event)
        .options(
            joinedload(Event.tasks),
            joinedload(Event.budget_items),
            joinedload(Event.milestones),
            joinedload(Event.checklist_items),
        )
        .filter(Event.id == event_id)
        .first()
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    rows, ai_ran = _persist_verification_run(event, db, include_ai=True)
    passed_count = sum(1 for r in rows if r.status == "passed")
    failed_count = sum(1 for r in rows if r.status == "failed")
    warning_count = sum(1 for r in rows if r.status == "warning")

    db.add(
        AgentActivity(
            event_id=event.id,
            agent_name="Devil's Advocate",
            action_summary=(
                f"Independent verification completed: {failed_count} failed, "
                f"{warning_count} warnings ({event.verification_status.upper()})"
            ),
            detail=(
                "Deterministic Python rule engine + Gemini qualitative review."
                if ai_ran
                else "Deterministic Python rule engine only (Demo/Offline mode)."
            ),
        )
    )
    db.commit()
    for r in rows:
        db.refresh(r)

    return VerificationRunResponseSchema(
        event_id=event.id,
        verification_status=event.verification_status,
        passed_count=passed_count,
        failed_count=failed_count,
        warning_count=warning_count,
        ai_review_ran=ai_ran,
        checks=[
            AttentionItemSchema(
                id=c.id,
                event_id=event.id,
                event_code=event.code,
                event_name=event.name,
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
        ],
    )


def _serialize_change_proposal(record: ChangeProposal) -> ChangeProposalSchema:
    data = ChangeImpactDataSchema.model_validate_json(record.summary_json)
    return ChangeProposalSchema(
        id=record.id,
        event_id=record.event_id,
        status=record.status,
        data=data,
        created_at=record.created_at.isoformat() if record.created_at else "",
        approved_at=record.approved_at.isoformat() if record.approved_at else None,
    )


@router.get("/{event_id}/impact/proposals", response_model=list[ChangeProposalSchema])
def list_change_proposals(
    event_id: int, db: Session = Depends(get_db)
) -> list[ChangeProposalSchema]:
    _get_event_or_404(db, event_id)
    records = (
        db.query(ChangeProposal)
        .filter(ChangeProposal.event_id == event_id)
        .order_by(ChangeProposal.id.desc())
        .all()
    )
    return [_serialize_change_proposal(r) for r in records]


@router.post(
    "/{event_id}/impact/simulate",
    response_model=ChangeProposalSchema,
    status_code=status.HTTP_201_CREATED,
)
def simulate_event_change(
    event_id: int,
    payload: ChangeSimulateRequest,
    db: Session = Depends(get_db),
) -> ChangeProposalSchema:
    event = (
        db.query(Event)
        .options(joinedload(Event.tasks), joinedload(Event.budget_items))
        .filter(Event.id == event_id)
        .first()
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    if payload.budget_item_id is not None and not any(
        b.id == payload.budget_item_id for b in event.budget_items
    ):
        raise HTTPException(status_code=404, detail="Budget item not found for this event")

    impact = simulate_change_impact(event, payload)
    record = ChangeProposal(
        event_id=event.id,
        status="pending",
        summary_json=impact.model_dump_json(),
    )
    db.add(record)
    db.add(
        AgentActivity(
            event_id=event.id,
            agent_name="Workhorse",
            action_summary="Simulated Change Impact proposal (awaiting organiser approval)",
            detail=impact.impact_summary,
        )
    )
    db.commit()
    db.refresh(record)
    return _serialize_change_proposal(record)


@router.post(
    "/{event_id}/impact/{proposal_id}/approve",
    response_model=ChangeProposalSchema,
)
def approve_change_proposal(
    event_id: int, proposal_id: int, db: Session = Depends(get_db)
) -> ChangeProposalSchema:
    event = (
        db.query(Event)
        .options(
            joinedload(Event.tasks),
            joinedload(Event.budget_items),
            joinedload(Event.milestones),
            joinedload(Event.checklist_items),
        )
        .filter(Event.id == event_id)
        .first()
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    record = (
        db.query(ChangeProposal)
        .filter(ChangeProposal.id == proposal_id, ChangeProposal.event_id == event_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Change proposal not found")

    if record.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This change proposal has already been approved.",
        )

    impact = ChangeImpactDataSchema.model_validate_json(record.summary_json)

    event.allocated_budget = impact.after_budget
    event.expected_attendees = impact.after_attendees

    if impact.cost_delta != 0:
        if impact.budget_item_id is not None:
            target = next(
                (b for b in event.budget_items if b.id == impact.budget_item_id), None
            )
            if target is not None:
                target.planned_amount = max(0, target.planned_amount + impact.cost_delta)
                if impact.reason:
                    target.notes = (
                        f"{target.notes} · Change approved: {impact.reason}".strip(" ·")
                    )
        else:
            new_item = BudgetItem(
                event_id=event.id,
                category=impact.target_category or "Change Impact Adjustment",
                planned_amount=max(0, impact.cost_delta),
                actual_amount=0,
                vendor="Change Impact Engine",
                notes=impact.reason or "Approved scope/cost revision",
            )
            db.add(new_item)
            db.flush()
            event.budget_items.append(new_item)

    record.status = "approved"
    record.approved_at = utcnow()

    # Re-run deterministic verification on updated state
    _persist_verification_run(event, db, include_ai=False)

    db.add(
        AgentActivity(
            event_id=event.id,
            agent_name="Workhorse",
            action_summary=f"Approved Change Proposal #{record.id} and updated budget/attendees",
            detail=impact.impact_summary,
        )
    )
    db.commit()
    db.refresh(record)
    return _serialize_change_proposal(record)
