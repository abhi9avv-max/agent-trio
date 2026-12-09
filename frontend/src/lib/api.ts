import type {
  AgentActivityItem,
  AttentionItem,
  BudgetItem,
  BudgetItemPayload,
  ChangeProposal,
  ChangeSimulatePayload,
  ChecklistItem,
  DashboardResponse,
  EventCreatePayload,
  EventDetail,
  EventSummary,
  MastermindApprovalResponse,
  ProposedPlan,
  TaskItem,
  TaskPayload,
  VerificationRunResponse,
} from "../types/operations";

interface ValidationErrorItem {
  loc?: Array<string | number>;
  msg?: string;
}

export class ApiError extends Error {
  fieldErrors: Record<string, string>;

  constructor(message: string, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.name = "ApiError";
    this.fieldErrors = fieldErrors;
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
    },
    ...init,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    const fieldErrors: Record<string, string> = {};
    try {
      const payload = (await response.json()) as {
        detail?: string | ValidationErrorItem[];
      };
      if (typeof payload.detail === "string") {
        message = payload.detail;
      } else if (Array.isArray(payload.detail)) {
        const msgs: string[] = [];
        for (const item of payload.detail) {
          const msg = item.msg ?? "Invalid value";
          msgs.push(msg);
          const field = item.loc?.[item.loc.length - 1];
          if (typeof field === "string" && field !== "body") {
            fieldErrors[field] = msg.replace(/^Value error,\s*/i, "");
          }
        }
        if (msgs.length > 0) {
          message = msgs[0].replace(/^Value error,\s*/i, "");
        }
      }
    } catch {
      // keep default HTTP status message
    }
    throw new ApiError(message, fieldErrors);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function fetchDashboard(): Promise<DashboardResponse> {
  return requestJson<DashboardResponse>("/api/dashboard");
}

export function fetchEvents(): Promise<EventSummary[]> {
  return requestJson<EventSummary[]>("/api/events");
}

export function fetchEventDetail(eventId: number): Promise<EventDetail> {
  return requestJson<EventDetail>(`/api/events/${eventId}`);
}

export function createEvent(payload: EventCreatePayload): Promise<EventDetail> {
  return requestJson<EventDetail>("/api/events", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function toggleAcknowledgeCheck(checkId: number): Promise<AttentionItem> {
  return requestJson<AttentionItem>(`/api/dashboard/checks/${checkId}/acknowledge`, {
    method: "POST",
  });
}

export function createTask(eventId: number, payload: TaskPayload): Promise<TaskItem> {
  return requestJson<TaskItem>(`/api/events/${eventId}/tasks`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateTask(
  eventId: number,
  taskId: number,
  payload: Partial<TaskPayload>
): Promise<TaskItem> {
  return requestJson<TaskItem>(`/api/events/${eventId}/tasks/${taskId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteTask(eventId: number, taskId: number): Promise<void> {
  return requestJson<void>(`/api/events/${eventId}/tasks/${taskId}`, {
    method: "DELETE",
  });
}

export function createBudgetItem(
  eventId: number,
  payload: BudgetItemPayload
): Promise<BudgetItem> {
  return requestJson<BudgetItem>(`/api/events/${eventId}/budget`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteBudgetItem(eventId: number, itemId: number): Promise<void> {
  return requestJson<void>(`/api/events/${eventId}/budget/${itemId}`, {
    method: "DELETE",
  });
}

export function createChecklistItem(
  eventId: number,
  title: string
): Promise<ChecklistItem> {
  return requestJson<ChecklistItem>(`/api/events/${eventId}/checklist`, {
    method: "POST",
    body: JSON.stringify({ title }),
  });
}

export function updateChecklistItem(
  eventId: number,
  itemId: number,
  is_completed: boolean
): Promise<ChecklistItem> {
  return requestJson<ChecklistItem>(`/api/events/${eventId}/checklist/${itemId}`, {
    method: "PATCH",
    body: JSON.stringify({ is_completed }),
  });
}

export function deleteChecklistItem(eventId: number, itemId: number): Promise<void> {
  return requestJson<void>(`/api/events/${eventId}/checklist/${itemId}`, {
    method: "DELETE",
  });
}

export function fetchMastermindPlans(eventId: number): Promise<ProposedPlan[]> {
  return requestJson<ProposedPlan[]>(`/api/events/${eventId}/mastermind/plans`);
}

export function generateMastermindPlan(
  eventId: number,
  forceDemo = false
): Promise<ProposedPlan> {
  return requestJson<ProposedPlan>(`/api/events/${eventId}/mastermind/generate`, {
    method: "POST",
    body: JSON.stringify({ force_demo: forceDemo }),
  });
}

export function approveMastermindPlan(
  eventId: number,
  planId: number
): Promise<MastermindApprovalResponse> {
  return requestJson<MastermindApprovalResponse>(
    `/api/events/${eventId}/mastermind/plans/${planId}/approve`,
    { method: "POST" }
  );
}

export function fetchAllActivity(
  eventId?: number,
  agentName?: string
): Promise<AgentActivityItem[]> {
  const params = new URLSearchParams();
  if (eventId !== undefined) params.set("event_id", String(eventId));
  if (agentName) params.set("agent_name", agentName);
  const qs = params.toString();
  return requestJson<AgentActivityItem[]>(`/api/dashboard/activity${qs ? `?${qs}` : ""}`);
}

export function fetchAllVerificationChecks(
  eventId?: number
): Promise<AttentionItem[]> {
  const qs = eventId !== undefined ? `?event_id=${eventId}` : "";
  return requestJson<AttentionItem[]>(`/api/dashboard/verification${qs}`);
}

export function runEventVerification(
  eventId: number
): Promise<VerificationRunResponse> {
  return requestJson<VerificationRunResponse>(`/api/events/${eventId}/verify`, {
    method: "POST",
  });
}

export function fetchChangeProposals(eventId: number): Promise<ChangeProposal[]> {
  return requestJson<ChangeProposal[]>(`/api/events/${eventId}/impact/proposals`);
}

export function simulateChangeImpact(
  eventId: number,
  payload: ChangeSimulatePayload
): Promise<ChangeProposal> {
  return requestJson<ChangeProposal>(`/api/events/${eventId}/impact/simulate`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function approveChangeProposal(
  eventId: number,
  proposalId: number
): Promise<ChangeProposal> {
  return requestJson<ChangeProposal>(
    `/api/events/${eventId}/impact/${proposalId}/approve`,
    { method: "POST" }
  );
}
