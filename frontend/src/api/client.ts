import type {
  AdminSettings,
  DraftReplyResponse,
  HealthResponse,
  LoginResponse,
  PublicTicketTrack,
  QueueItem,
  ReportsSummary,
  RoutingRuleItem,
  RoutingRulePayload,
  StaffUser,
  TicketClassifyRoutePayload,
  TicketCreatePayload,
  TicketDetail,
  TicketStatus,
  TicketSummary,
} from '../types/ticket';

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '';
const TOKEN_STORAGE_KEY = 'cehpoint_staff_token';

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    // ignore storage errors
  }
}

export function clearStoredToken(): void {
  try {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
}

async function request<T>(
  path: string,
  init?: RequestInit & { requireAuth?: boolean }
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init?.headers as Record<string, string>) ?? {}),
  };

  if (init?.requireAuth) {
    const token = getStoredToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (typeof data?.detail === 'string') {
        message = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail.length > 0) {
        message = data.detail
          .map((d: { msg?: string }) => d.msg)
          .filter(Boolean)
          .join('; ');
      }
    } catch {
      // ignore non-JSON error payloads
    }
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>('/api/health');
}

export function loginStaff(email: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
}

export function fetchCurrentStaff(): Promise<StaffUser> {
  return request<StaffUser>('/api/auth/me', {
    requireAuth: true,
  });
}

export function createTicket(payload: TicketCreatePayload): Promise<TicketDetail> {
  return request<TicketDetail>('/api/tickets', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function trackPublicTicket(
  ticketNumber: string,
  email: string
): Promise<PublicTicketTrack> {
  const query = new URLSearchParams({
    ticket_number: ticketNumber.trim().toUpperCase(),
    email: email.trim(),
  });
  return request<PublicTicketTrack>(`/api/tickets/track?${query.toString()}`);
}

export function fetchQueues(): Promise<QueueItem[]> {
  return request<QueueItem[]>('/api/queues', {
    requireAuth: true,
  });
}

export function fetchTickets(params?: {
  queueId?: number | null;
  search?: string;
}): Promise<TicketSummary[]> {
  const query = new URLSearchParams();
  if (params?.queueId !== undefined && params.queueId !== null) {
    query.set('queue_id', String(params.queueId));
  }
  if (params?.search && params.search.trim().length > 0) {
    query.set('search', params.search.trim());
  }
  const qs = query.toString();
  return request<TicketSummary[]>(`/api/tickets${qs ? `?${qs}` : ''}`, {
    requireAuth: true,
  });
}

export function fetchTicketDetail(ticketRef: string | number): Promise<TicketDetail> {
  return request<TicketDetail>(`/api/tickets/${encodeURIComponent(String(ticketRef))}`, {
    requireAuth: true,
  });
}

export function classifyRouteTicket(
  ticketRef: string | number,
  payload: TicketClassifyRoutePayload
): Promise<TicketDetail> {
  return request<TicketDetail>(
    `/api/tickets/${encodeURIComponent(String(ticketRef))}/classify-route`,
    {
      method: 'PATCH',
      requireAuth: true,
      body: JSON.stringify(payload),
    }
  );
}

export function fetchRoutingRules(): Promise<RoutingRuleItem[]> {
  return request<RoutingRuleItem[]>('/api/admin/rules', {
    requireAuth: true,
  });
}

export function createRoutingRule(payload: RoutingRulePayload): Promise<RoutingRuleItem> {
  return request<RoutingRuleItem>('/api/admin/rules', {
    method: 'POST',
    requireAuth: true,
    body: JSON.stringify(payload),
  });
}

export function updateRoutingRule(
  ruleId: number,
  payload: Partial<RoutingRulePayload>
): Promise<RoutingRuleItem> {
  return request<RoutingRuleItem>(`/api/admin/rules/${ruleId}`, {
    method: 'PATCH',
    requireAuth: true,
    body: JSON.stringify(payload),
  });
}

export function reorderRoutingRules(orderedRuleIds: number[]): Promise<RoutingRuleItem[]> {
  return request<RoutingRuleItem[]>('/api/admin/rules/reorder', {
    method: 'POST',
    requireAuth: true,
    body: JSON.stringify({ ordered_rule_ids: orderedRuleIds }),
  });
}

export function deleteRoutingRule(ruleId: number): Promise<void> {
  return request<void>(`/api/admin/rules/${ruleId}`, {
    method: 'DELETE',
    requireAuth: true,
  });
}

export function fetchAdminSettings(): Promise<AdminSettings> {
  return request<AdminSettings>('/api/admin/settings', {
    requireAuth: true,
  });
}

export function updateAdminSettings(confidenceThreshold: number): Promise<AdminSettings> {
  return request<AdminSettings>('/api/admin/settings', {
    method: 'PATCH',
    requireAuth: true,
    body: JSON.stringify({ confidence_threshold: confidenceThreshold }),
  });
}

export function postTicketMessage(
  ticketRef: string | number,
  body: string,
  isInternalNote: boolean
): Promise<TicketDetail> {
  return request<TicketDetail>(
    `/api/tickets/${encodeURIComponent(String(ticketRef))}/messages`,
    {
      method: 'POST',
      requireAuth: true,
      body: JSON.stringify({ body, is_internal_note: isInternalNote }),
    }
  );
}

export function updateTicketStatus(
  ticketRef: string | number,
  status: TicketStatus
): Promise<TicketDetail> {
  return request<TicketDetail>(
    `/api/tickets/${encodeURIComponent(String(ticketRef))}/status`,
    {
      method: 'PATCH',
      requireAuth: true,
      body: JSON.stringify({ status }),
    }
  );
}

export function draftTicketReply(ticketRef: string | number): Promise<DraftReplyResponse> {
  return request<DraftReplyResponse>(
    `/api/tickets/${encodeURIComponent(String(ticketRef))}/draft-reply`,
    {
      method: 'POST',
      requireAuth: true,
    }
  );
}

export function fetchReportsSummary(): Promise<ReportsSummary> {
  return request<ReportsSummary>('/api/reports/summary', {
    requireAuth: true,
  });
}
