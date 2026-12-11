export type TicketStatus = 'open' | 'in_progress' | 'waiting' | 'resolved';
export type TicketCategory = 'billing' | 'technical' | 'security_incident' | 'account' | 'other';
export type TicketUrgency = 'low' | 'medium' | 'high' | 'critical';
export type StaffRole = 'admin' | 'agent';

export interface StaffUser {
  id: number;
  name: string;
  email: string;
  role: StaffRole;
  assigned_queue_id: number | null;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: StaffUser;
}

export interface QueueItem {
  id: number;
  name: string;
  description: string;
  ticket_count: number;
  open_count: number;
}

export interface MessageItem {
  id: number;
  ticket_id: number;
  sender_type: 'customer' | 'agent' | 'system';
  is_internal_note: boolean;
  body: string;
  created_at: string;
}

export interface CorrectionItem {
  id: number;
  ticket_id: number;
  agent_id: number | null;
  field_changed: 'category' | 'urgency' | 'queue';
  old_value: string | null;
  new_value: string;
  created_at: string;
}

export interface PublicMessageItem {
  id: number;
  sender_type: 'customer' | 'agent' | 'system';
  body: string;
  created_at: string;
}

export interface PublicTicketTrack {
  ticket_number: string;
  customer_name: string;
  customer_email: string;
  subject: string;
  status: TicketStatus;
  queue_name: string;
  created_at: string;
  updated_at: string;
  messages: PublicMessageItem[];
}

export interface TicketSummary {
  id: number;
  ticket_number: string;
  customer_name: string;
  customer_email: string;
  subject: string;
  detected_language: string | null;
  detected_script: string | null;
  category: TicketCategory | null;
  urgency: TicketUrgency | null;
  confidence_score: number | null;
  status: TicketStatus;
  queue_id: number;
  queue_name: string;
  sla_due_at: string | null;
  created_at: string;
  updated_at: string;
  message_count: number;
  latest_message_preview: string | null;
}

export interface TicketDetail extends TicketSummary {
  messages: MessageItem[];
  corrections: CorrectionItem[];
}

export interface TicketCreatePayload {
  customer_name: string;
  customer_email: string;
  subject: string;
  body: string;
}

export interface TicketClassifyRoutePayload {
  category?: TicketCategory;
  urgency?: TicketUrgency;
  queue_id?: number;
}

export interface RoutingRuleItem {
  id: number;
  priority_order: number;
  condition_category: string;
  condition_urgency: string;
  condition_language: string;
  target_queue_id: number;
  target_queue_name: string;
  is_active: boolean;
}

export interface RoutingRulePayload {
  priority_order: number;
  condition_category: string;
  condition_urgency: string;
  condition_language: string;
  target_queue_id: number;
  is_active: boolean;
}

export interface AdminSettings {
  confidence_threshold: number;
  default_queue: string;
  sla_minutes: Record<string, number>;
  llm_endpoint: string;
  llm_model: string;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  default_queue: string;
  confidence_threshold: number;
}
