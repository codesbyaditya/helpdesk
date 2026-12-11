from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

CategoryLiteral = Literal["billing", "technical", "security_incident", "account", "other"]
UrgencyLiteral = Literal["low", "medium", "high", "critical"]
RuleCategoryLiteral = Literal["any", "billing", "technical", "security_incident", "account", "other"]
RuleUrgencyLiteral = Literal["any", "low", "medium", "high", "critical"]
RuleLanguageLiteral = Literal["any", "en", "hi", "bn", "hinglish", "banglish"]
TicketStatusLiteral = Literal["open", "in_progress", "waiting", "resolved"]


class TicketCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=160)
    customer_email: EmailStr
    subject: str = Field(..., min_length=1, max_length=300)
    body: str = Field(..., min_length=1, max_length=20000)

    @field_validator("customer_name", "subject", "body")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace only.")
        return cleaned


class TicketImportRequest(BaseModel):
    from_name: str = Field(..., min_length=1, max_length=160)
    from_email: EmailStr
    subject: str = Field(..., min_length=1, max_length=300)
    body: str = Field(..., min_length=1, max_length=20000)
    timestamp: Optional[datetime] = None

    @field_validator("from_name", "subject", "body")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace only.")
        return cleaned


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    sender_type: str
    is_internal_note: bool
    body: str
    created_at: datetime


class PublicMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender_type: str
    body: str
    created_at: datetime


class PublicTicketTrackResponse(BaseModel):
    ticket_number: str
    customer_name: str
    customer_email: str
    subject: str
    status: str
    queue_name: str
    created_at: datetime
    updated_at: datetime
    messages: List[PublicMessageResponse] = []


class TicketSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_number: str
    customer_name: str
    customer_email: str
    subject: str
    detected_language: Optional[str] = None
    detected_script: Optional[str] = None
    category: Optional[str] = None
    urgency: Optional[str] = None
    confidence_score: Optional[float] = None
    status: str
    queue_id: int
    queue_name: str
    sla_due_at: Optional[datetime] = None
    sla_remaining_seconds: Optional[int] = None
    sla_breached: bool = False
    first_responded_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    latest_message_preview: Optional[str] = None


class CorrectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    agent_id: Optional[int] = None
    field_changed: str
    old_value: Optional[str] = None
    new_value: str
    created_at: datetime


class TicketDetailResponse(TicketSummaryResponse):
    messages: List[MessageResponse] = []
    corrections: List[CorrectionResponse] = []


class TicketClassifyRouteRequest(BaseModel):
    category: Optional[CategoryLiteral] = None
    urgency: Optional[UrgencyLiteral] = None
    queue_id: Optional[int] = Field(default=None, ge=1)


class TicketMessageCreateRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=20000)
    is_internal_note: bool = False

    @field_validator("body")
    @classmethod
    def strip_non_empty_body(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message body cannot be empty or whitespace only.")
        return cleaned


class TicketStatusUpdateRequest(BaseModel):
    status: TicketStatusLiteral


class DraftReplyResponse(BaseModel):
    draft: str
    language: str
    source: Literal["llm", "fallback"]


class LanguageVolumeItem(BaseModel):
    language: str
    count: int
    scripts: dict[str, int]


class CategoryUrgencyItem(BaseModel):
    category: str
    count: int
    low: int
    medium: int
    high: int
    critical: int


class LanguageAccuracyItem(BaseModel):
    language: str
    total_tickets: int
    corrected_tickets: int
    accuracy_pct: Optional[float] = None


class ReportsSummaryResponse(BaseModel):
    total_tickets: int
    open_count: int
    in_progress_count: int
    waiting_count: int
    resolved_count: int
    sla_breached_count: int
    avg_first_response_minutes: Optional[float] = None
    overall_routing_accuracy_pct: Optional[float] = None
    classified_tickets_count: int
    corrected_routing_count: int
    volume_by_language: List[LanguageVolumeItem]
    volume_by_category: List[CategoryUrgencyItem]
    volume_by_urgency: dict[str, int]
    per_language_accuracy: List[LanguageAccuracyItem]
    benchmark_report: Optional[dict] = None


class RoutingRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    priority_order: int
    condition_category: str
    condition_urgency: str
    condition_language: str
    target_queue_id: int
    target_queue_name: str
    is_active: bool


class RoutingRuleCreateRequest(BaseModel):
    priority_order: int = Field(default=100, ge=1, le=9999)
    condition_category: RuleCategoryLiteral = "any"
    condition_urgency: RuleUrgencyLiteral = "any"
    condition_language: RuleLanguageLiteral = "any"
    target_queue_id: int = Field(..., ge=1)
    is_active: bool = True


class RoutingRuleUpdateRequest(BaseModel):
    priority_order: Optional[int] = Field(default=None, ge=1, le=9999)
    condition_category: Optional[RuleCategoryLiteral] = None
    condition_urgency: Optional[RuleUrgencyLiteral] = None
    condition_language: Optional[RuleLanguageLiteral] = None
    target_queue_id: Optional[int] = Field(default=None, ge=1)
    is_active: Optional[bool] = None


class RoutingRuleReorderRequest(BaseModel):
    ordered_rule_ids: List[int] = Field(..., min_length=1)


class AdminSettingsResponse(BaseModel):
    confidence_threshold: float
    default_queue: str
    sla_minutes: dict[str, int]
    llm_endpoint: str
    llm_model: str


class AdminSettingsUpdateRequest(BaseModel):
    confidence_threshold: float = Field(..., ge=0.0, le=1.0)


class QueueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    ticket_count: int
    open_count: int


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=256)


class StaffUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    assigned_queue_id: Optional[int] = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: StaffUserResponse
