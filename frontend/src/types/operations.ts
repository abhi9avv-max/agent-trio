export interface SystemStatus {
  demo_mode: boolean;
  provider_label: string;
  database_engine: string;
  active_phase: string;
}

export interface DashboardMetrics {
  active_events: number;
  total_allocated_budget: number;
  actual_expenditure: number;
  budget_utilization_pct: number;
  pending_tasks: number;
  completed_tasks: number;
  critical_risks: number;
  warning_risks: number;
  verified_events: number;
}

export interface AttentionItem {
  id: number;
  event_id: number;
  event_code: string;
  event_name: string;
  rule_code: string;
  title: string;
  severity: "critical" | "warning" | "info" | string;
  status: "failed" | "warning" | "passed" | string;
  source: string;
  explanation: string;
  suggested_correction: string;
  acknowledged: boolean;
}

export interface EventSummary {
  id: number;
  code: string;
  name: string;
  event_type: string;
  event_date: string;
  start_time: string;
  end_time: string;
  venue_name: string;
  location: string;
  allocated_budget: number;
  actual_expenditure: number;
  expected_attendees: number;
  venue_capacity: number | null;
  status: string;
  verification_status: "verified" | "failed" | "needs_review" | string;
  pending_tasks: number;
  completed_tasks: number;
  critical_risks: number;
  is_demo_seed: boolean;
  created_at: string;
  updated_at: string;
}

export interface MilestoneSummary {
  id: number;
  event_id: number;
  event_code: string;
  event_name: string;
  title: string;
  due_date: string;
  time_label: string;
  owner_role: string;
  status: "upcoming" | "on_track" | "at_risk" | "blocked" | string;
}

export interface AgentActivityItem {
  id: number;
  event_id: number;
  event_code: string;
  agent_name: string;
  action_summary: string;
  detail: string;
  created_at: string;
}

export interface DashboardResponse {
  system: SystemStatus;
  metrics: DashboardMetrics;
  attention_queue: AttentionItem[];
  events: EventSummary[];
  upcoming_milestones: MilestoneSummary[];
  recent_agent_activity: AgentActivityItem[];
}

export interface TaskItem {
  id: number;
  title: string;
  owner: string;
  category: string;
  due_at: string;
  status: string;
  priority: string;
  dependency_label: string | null;
}

export interface BudgetItem {
  id: number;
  category: string;
  planned_amount: number;
  actual_amount: number;
  vendor: string;
  notes: string;
}

export interface ChecklistItem {
  id: number;
  title: string;
  is_completed: boolean;
}

export interface EventDetail {
  summary: EventSummary;
  description: string;
  special_requirements: string;
  additional_notes: string;
  tasks: TaskItem[];
  budget_items: BudgetItem[];
  milestones: MilestoneSummary[];
  checks: AttentionItem[];
  agent_activity: AgentActivityItem[];
  checklist_items: ChecklistItem[];
}

export interface TaskPayload {
  title: string;
  owner: string;
  due_at: string;
  status: string;
  priority: string;
}

export interface BudgetItemPayload {
  category: string;
  description: string;
  planned_amount: number;
  actual_amount: number;
}

export interface MastermindTaskProposal {
  title: string;
  description: string;
  priority: string;
  deadline: string;
  owner_role: string;
}

export interface MastermindBudgetProposal {
  category: string;
  description: string;
  planned_amount: number;
}

export interface MastermindTimelineProposal {
  phase_label: string;
  timeframe: string;
  milestone: string;
}

export interface MastermindRiskProposal {
  title: string;
  severity: string;
  mitigation: string;
}

export interface MastermindPlanData {
  event_strategy: string;
  tasks: MastermindTaskProposal[];
  budget_allocations: MastermindBudgetProposal[];
  preparation_timeline: MastermindTimelineProposal[];
  potential_risks: MastermindRiskProposal[];
}

export interface ProposedPlan {
  id: number;
  event_id: number;
  status: "pending" | "approved" | string;
  source: "gemini" | "demo" | string;
  model_name: string;
  is_demo: boolean;
  plan: MastermindPlanData;
  created_at: string;
  approved_at: string | null;
}

export interface MastermindApprovalResponse {
  plan: ProposedPlan;
  tasks_added: number;
  budget_items_added: number;
}

export interface VerificationRunResponse {
  event_id: number;
  verification_status: "verified" | "failed" | "needs_review" | string;
  passed_count: number;
  failed_count: number;
  warning_count: number;
  ai_review_ran: boolean;
  checks: AttentionItem[];
}

export interface ChangeSimulatePayload {
  new_allocated_budget?: number;
  new_expected_attendees?: number;
  budget_item_id?: number;
  cost_delta: number;
  target_category: string;
  reason: string;
}

export interface AffectedCategory {
  category: string;
  before_planned: number;
  after_planned: number;
  delta: number;
  note: string;
}

export interface ChangeImpactData {
  before_budget: number;
  after_budget: number;
  before_planned_total: number;
  after_planned_total: number;
  before_actual_total: number;
  before_remaining: number;
  after_remaining: number;
  before_attendees: number;
  after_attendees: number;
  venue_capacity: number | null;
  budget_item_id: number | null;
  target_category: string;
  cost_delta: number;
  reason: string;
  impact_summary: string;
  affected_categories: AffectedCategory[];
  rebalancing_suggestions: string[];
  affected_tasks: string[];
  risk_findings: string[];
  projected_verification_status: string;
}

export interface ChangeProposal {
  id: number;
  event_id: number;
  status: "pending" | "approved" | string;
  data: ChangeImpactData;
  created_at: string;
  approved_at: string | null;
}

export interface EventCreatePayload {
  name: string;
  event_type: string;
  description: string;
  event_date: string;
  start_time: string;
  end_time: string;
  venue_name: string;
  location: string;
  expected_attendees: number;
  venue_capacity: number | null;
  allocated_budget: number;
  special_requirements: string;
  additional_notes: string;
}
