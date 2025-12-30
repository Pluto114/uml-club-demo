from __future__ import annotations
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str

class MeResponse(BaseModel):
    username: str
    role: str
    association_id: Optional[int] = None

class AttachmentOut(BaseModel):
    original_name: str
    url: str
    mime_type: str
    size_bytes: int

class AssocAppOut(BaseModel):
    app_id: str
    applicant_username: str
    name: str
    type: Optional[str] = None
    description: Optional[str] = None
    initial_members: Optional[str] = None
    advisor: Optional[str] = None
    status: str
    created_at: datetime
    prelim_comment: Optional[str] = None
    final_comment: Optional[str] = None
    attachments: List[AttachmentOut] = Field(default_factory=list)

class EventAppOut(BaseModel):
    app_id: str
    association_name: str
    applicant_username: str
    name: str
    theme: Optional[str] = None
    form: Optional[str] = None
    detail: Optional[str] = None
    expected_people: Optional[int] = None
    start_at: datetime
    duration_hours: float
    venue_1: Optional[str] = None
    venue_2: Optional[str] = None
    budget: float
    status: str
    created_at: datetime
    minister_comment: Optional[str] = None
    venue_hold_until: Optional[datetime] = None
    attachments: List[AttachmentOut] = Field(default_factory=list)

class NoticeOut(BaseModel):
    id: int
    association_name: str
    title: str
    content: str
    created_at: datetime
    publish_due_at: datetime

class ApprovalRecordOut(BaseModel):
    target_type: str
    target_id: str
    action: str
    decision: str
    comment: Optional[str]
    operator_username: str
    operator_role: str
    ip: Optional[str]
    created_at: datetime
