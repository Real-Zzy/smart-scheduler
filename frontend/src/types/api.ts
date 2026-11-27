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
  candidate_set?: string | null;
  original_start?: string | null;
  original_end?: string | null;
}
export interface Booking {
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
  candidate_id: string;
  ordinal: number;
  start: string;
  end: string;
  timezone: string;
}
export interface AgentResponse {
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
    message?: string;
    code?: string;
  };
}
