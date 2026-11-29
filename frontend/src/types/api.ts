export type Mode = "mock" | "live";
export interface Pending {
  action_id: string;
  session_id: string;
  mode: Mode;
  kind: string;
  payload_hash: string;
  expires_at: string;
}
export interface Session {
  id: string;
  title: string;
  timezone: string;
  mode: Mode;
  updated_at: string;
  pending?: Pending | null;
  expired_pending?: Pending | null;
  candidate_set?: string | null;
  original_start?: string | null;
  original_end?: string | null;
}
export interface Booking {
  guests?: string[];
  uid: string;
  title: string;
  start: string;
  end: string;
  status: string;
  attendees: { name: string; email: string }[];
  previous_uid?: string | null;
  replacement_uid?: string | null;
}
export interface Slot {
  recommendation?: {
    score: number;
    factors: Record<string, number>;
    explanation: string;
    limitations: string[];
  } | null;
  candidate_id: string;
  ordinal: number;
  start: string;
  end: string;
  timezone: string;
}
export interface AgentResponse {
  event_type?: (EventTypeSettings & { slug?: string }) | null;
  approval_action_id?: string | null;
  plan?: TaskPlan | null;
  daily_summary?: DailySummary | null;
  candidate_set?: string | null;
  original_start?: string | null;
  original_end?: string | null;
  text: string;
  status: string;
  questions: string[];
  bookings: { candidate_id: string; ordinal: number; booking: Booking }[];
  slots: Slot[];
  preview: Record<string, unknown> | null;
  action_state: string | null;
  booking_status: string | null;
  event: string | null;
  display_timezone: string | null;
  recovery_info: {
    status: string;
    safe_next_actions: string[];
    new_confirmation_required: boolean;
    retryable_read: boolean;
    causal_proof: boolean;
  } | null;
  tool_results: {
    name: string;
    complete: boolean;
    limitation: string | null;
    count: number;
  }[];
}
export interface Message {
  id: string;
  sequence: number;
  role: string;
  content: string;
  response: AgentResponse | null;
}
export interface Config {
  mode: Mode;
  timezone: string;
  model: string | null;
  cal_configured: boolean;
  model_configured: boolean;
  csrf: string;
  provider: string;
}
export interface Page {
  bookings: Booking[];
  complete: boolean;
  limitation: string | null;
}
export interface StreamEvent {
  event_id: string;
  request_id: string;
  session_id: string;
  type: string;
  timestamp: string;
  data: {
    response?: AgentResponse;
    phase?: string;
    intent?: string;
    name?: string;
    duration_ms?: number;
    input_tokens?: number;
    output_tokens?: number;
    total_tokens?: number;
    task_count?: number;
    status?: string;
    trace_reference?: string;
    message?: string;
    code?: string;
  };
}

export interface DailySummary {
  day: string;
  timezone: string;
  complete: boolean;
  limitation: string | null;
  meeting_count: number;
  upcoming_count: number;
  completed_count: number;
  pending_count: number;
  scheduled_minutes: number;
  occupied_minutes: number;
  working_occupied_minutes: number;
  working_start: string;
  working_end: string;
  unallocated: { start: string; end: string }[];
  longest_unallocated_minutes: number;
  overlaps: { start: string; end: string }[];
  earliest_start: string | null;
  latest_end: string | null;
  upcoming: Booking[];
  notice: string;
}
export interface TaskPlan {
  plan_id: string;
  session_id: string;
  mode: Mode;
  originating_request_id: string;
  status: string;
  active_task_id: string | null;
  aggregate_result: string | null;
  ordered_tasks: {
    task_id: string;
    description: string;
    intent: string;
    status: string;
    requires_confirmation: boolean;
    dependencies: string[];
    error: string | null;
    result: { text: string; action_state: string | null } | null;
  }[];
}

export interface EventTypeSettings {
  title: string;
  description: string;
  duration: number;
  durations: number[];
}
export interface EditableEventType extends EventTypeSettings {
  id: number;
}
export interface EventTypeEdit extends EventTypeSettings {
  event_type_id: number;
}

export interface EventTypeCreation extends EventTypeSettings {
  slug: string;
}

export interface WorkingHours {
  name: string;
  timezone: string;
  days: { day: string; periods: { start: string; end: string }[] }[];
  overrides: { date: string; periods: { start: string; end: string }[] }[];
}
