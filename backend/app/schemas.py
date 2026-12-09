"""Pydantic API schemas for AGENT TRIO."""

from datetime import date, time
from pydantic import BaseModel, Field, field_validator, model_validator


class SystemStatusSchema(BaseModel):
    demo_mode: bool
    provider_label: str
    database_engine: str
    active_phase: str


class DashboardMetricsSchema(BaseModel):
    active_events: int
    total_allocated_budget: int
    actual_expenditure: int
    budget_utilization_pct: float
    pending_tasks: int
    completed_tasks: int
    critical_risks: int
    warning_risks: int
    verified_events: int


class AttentionItemSchema(BaseModel):
    id: int
    event_id: int
    event_code: str
    event_name: str
    rule_code: str
    title: str
    severity: str
    status: str
    source: str
    explanation: str
    suggested_correction: str
    acknowledged: bool


class EventSummarySchema(BaseModel):
    id: int
    code: str
    name: str
    event_type: str
    event_date: str
    start_time: str
    end_time: str
    venue_name: str
    location: str
    allocated_budget: int
    actual_expenditure: int
    expected_attendees: int
    venue_capacity: int | None
    status: str
    verification_status: str
    pending_tasks: int
    completed_tasks: int
    critical_risks: int
    is_demo_seed: bool
    created_at: str
    updated_at: str


class MilestoneSummarySchema(BaseModel):
    id: int
    event_id: int
    event_code: str
    event_name: str
    title: str
    due_date: str
    time_label: str
    owner_role: str
    status: str


class AgentActivitySchema(BaseModel):
    id: int
    event_id: int
    event_code: str
    agent_name: str
    action_summary: str
    detail: str
    created_at: str


class DashboardResponseSchema(BaseModel):
    system: SystemStatusSchema
    metrics: DashboardMetricsSchema
    attention_queue: list[AttentionItemSchema]
    events: list[EventSummarySchema]
    upcoming_milestones: list[MilestoneSummarySchema]
    recent_agent_activity: list[AgentActivitySchema]


class TaskSchema(BaseModel):
    id: int
    title: str
    owner: str
    category: str
    due_at: str
    status: str
    priority: str
    dependency_label: str | None


class BudgetItemSchema(BaseModel):
    id: int
    category: str
    planned_amount: int
    actual_amount: int
    vendor: str
    notes: str


class ChecklistItemSchema(BaseModel):
    id: int
    title: str
    is_completed: bool


class EventDetailSchema(BaseModel):
    summary: EventSummarySchema
    description: str
    special_requirements: str
    additional_notes: str
    tasks: list[TaskSchema]
    budget_items: list[BudgetItemSchema]
    milestones: list[MilestoneSummarySchema]
    checks: list[AttentionItemSchema]
    agent_activity: list[AgentActivitySchema]
    checklist_items: list[ChecklistItemSchema]


class EventCreateSchema(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    event_type: str = Field(..., min_length=2, max_length=80)
    description: str = Field(default="", max_length=3000)
    event_date: str = Field(..., min_length=10, max_length=10)
    start_time: str = Field(..., min_length=5, max_length=5)
    end_time: str = Field(..., min_length=5, max_length=5)
    venue_name: str = Field(..., min_length=2, max_length=200)
    location: str = Field(..., min_length=2, max_length=200)
    expected_attendees: int = Field(..., ge=1, le=500000)
    venue_capacity: int | None = Field(default=None, ge=1, le=500000)
    allocated_budget: int = Field(..., gt=0, le=100000000)
    special_requirements: str = Field(default="", max_length=2000)
    additional_notes: str = Field(default="", max_length=2000)

    @field_validator(
        "name",
        "event_type",
        "venue_name",
        "location",
        "description",
        "special_requirements",
        "additional_notes",
        mode="before",
    )
    @classmethod
    def strip_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("name", "event_type", "venue_name", "location")
    @classmethod
    def require_non_blank(cls, value: str) -> str:
        if len(value.strip()) < 2:
            raise ValueError("Must be at least 2 characters.")
        return value

    @field_validator("event_date")
    @classmethod
    def validate_iso_date(cls, value: str) -> str:
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Event date must be a valid YYYY-MM-DD date.") from exc
        return value

    @field_validator("start_time", "end_time")
    @classmethod
    def validate_hhmm(cls, value: str) -> str:
        try:
            time.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Time must use HH:MM 24-hour format.") from exc
        if len(value) != 5 or value[2] != ":":
            raise ValueError("Time must use HH:MM format.")
        return value

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "EventCreateSchema":
        start = time.fromisoformat(self.start_time)
        end = time.fromisoformat(self.end_time)
        if end <= start:
            raise ValueError("End time must be after start time.")

        if self.venue_capacity is not None and self.expected_attendees > self.venue_capacity:
            raise ValueError(
                f"Expected attendees ({self.expected_attendees}) cannot exceed venue capacity ({self.venue_capacity})."
            )
        return self


VALID_TASK_STATUSES = {"todo", "in_progress", "completed", "blocked"}
VALID_TASK_PRIORITIES = {"low", "medium", "high", "critical"}


class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    owner: str = Field(default="Unassigned", min_length=1, max_length=100)
    due_at: str = Field(..., min_length=4, max_length=32)
    status: str = Field(default="todo")
    priority: str = Field(default="medium")

    @field_validator("title", "owner", "due_at", mode="before")
    @classmethod
    def strip_strings(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in VALID_TASK_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(sorted(VALID_TASK_STATUSES))}")
        return normalized

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in VALID_TASK_PRIORITIES:
            raise ValueError(f"Priority must be one of: {', '.join(sorted(VALID_TASK_PRIORITIES))}")
        return normalized


class TaskUpdateSchema(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    owner: str | None = Field(default=None, min_length=1, max_length=100)
    due_at: str | None = Field(default=None, min_length=4, max_length=32)
    status: str | None = None
    priority: str | None = None

    @field_validator("title", "owner", "due_at", mode="before")
    @classmethod
    def strip_strings(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.lower().strip()
        if normalized not in VALID_TASK_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(sorted(VALID_TASK_STATUSES))}")
        return normalized

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.lower().strip()
        if normalized not in VALID_TASK_PRIORITIES:
            raise ValueError(f"Priority must be one of: {', '.join(sorted(VALID_TASK_PRIORITIES))}")
        return normalized


class BudgetItemCreateSchema(BaseModel):
    category: str = Field(..., min_length=2, max_length=80)
    description: str = Field(default="", max_length=500)
    planned_amount: int = Field(..., ge=0, le=100000000)
    actual_amount: int = Field(..., ge=0, le=100000000)

    @field_validator("category", "description", mode="before")
    @classmethod
    def strip_strings(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ChecklistItemCreateSchema(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)

    @field_validator("title", mode="before")
    @classmethod
    def strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ChecklistItemUpdateSchema(BaseModel):
    is_completed: bool


class MastermindTaskSchema(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=500)
    priority: str = Field(default="medium")
    deadline: str = Field(..., min_length=4, max_length=32)
    owner_role: str = Field(..., min_length=2, max_length=100)

    @field_validator("priority")
    @classmethod
    def normalize_priority(cls, value: str) -> str:
        val = value.lower().strip()
        return val if val in VALID_TASK_PRIORITIES else "medium"


class MastermindBudgetSchema(BaseModel):
    category: str = Field(..., min_length=2, max_length=80)
    description: str = Field(default="", max_length=500)
    planned_amount: int = Field(..., ge=0, le=100000000)


class MastermindTimelineSchema(BaseModel):
    phase_label: str = Field(..., min_length=2, max_length=100)
    timeframe: str = Field(..., min_length=2, max_length=80)
    milestone: str = Field(..., min_length=2, max_length=240)


class MastermindRiskSchema(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    severity: str = Field(default="medium")
    mitigation: str = Field(..., min_length=2, max_length=400)


class MastermindPlanSchema(BaseModel):
    event_strategy: str = Field(..., min_length=10, max_length=2000)
    tasks: list[MastermindTaskSchema] = Field(..., min_length=1)
    budget_allocations: list[MastermindBudgetSchema] = Field(..., min_length=1)
    preparation_timeline: list[MastermindTimelineSchema] = Field(..., min_length=1)
    potential_risks: list[MastermindRiskSchema] = Field(..., min_length=1)


class MastermindGenerateRequest(BaseModel):
    force_demo: bool = False


class ProposedPlanSchema(BaseModel):
    id: int
    event_id: int
    status: str
    source: str
    model_name: str
    is_demo: bool
    plan: MastermindPlanSchema
    created_at: str
    approved_at: str | None


class MastermindApprovalResponseSchema(BaseModel):
    plan: ProposedPlanSchema
    tasks_added: int
    budget_items_added: int


class VerificationRunResponseSchema(BaseModel):
    event_id: int
    verification_status: str
    passed_count: int
    failed_count: int
    warning_count: int
    ai_review_ran: bool
    checks: list[AttentionItemSchema]


class ChangeSimulateRequest(BaseModel):
    new_allocated_budget: int | None = Field(default=None, gt=0, le=100000000)
    new_expected_attendees: int | None = Field(default=None, ge=1, le=500000)
    budget_item_id: int | None = None
    cost_delta: int = Field(default=0, ge=-50000000, le=50000000)
    target_category: str = Field(default="", max_length=80)
    reason: str = Field(default="", max_length=400)


class AffectedCategorySchema(BaseModel):
    category: str
    before_planned: int
    after_planned: int
    delta: int
    note: str


class ChangeImpactDataSchema(BaseModel):
    before_budget: int
    after_budget: int
    before_planned_total: int
    after_planned_total: int
    before_actual_total: int
    before_remaining: int
    after_remaining: int
    before_attendees: int
    after_attendees: int
    venue_capacity: int | None
    budget_item_id: int | None
    target_category: str
    cost_delta: int
    reason: str
    impact_summary: str
    affected_categories: list[AffectedCategorySchema]
    rebalancing_suggestions: list[str]
    affected_tasks: list[str]
    risk_findings: list[str]
    projected_verification_status: str


class ChangeProposalSchema(BaseModel):
    id: int
    event_id: int
    status: str
    data: ChangeImpactDataSchema
    created_at: str
    approved_at: str | None
