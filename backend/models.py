from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, Boolean, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from db import Base

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), index=True)  # MEMBER / PRESIDENT / MINISTER / TEACHER
    association_id: Mapped[Optional[int]] = mapped_column(ForeignKey("associations.id"), nullable=True)

    association = relationship("Association", back_populates="members", foreign_keys=[association_id])

class Association(Base):
    __tablename__ = "associations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="正常", index=True)  # 正常/年审中/冻结...
    president_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    president = relationship("User", foreign_keys=[president_user_id])
    members = relationship("User", back_populates="association", foreign_keys="User.association_id")

class Attachment(Base):
    __tablename__ = "attachments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_type: Mapped[str] = mapped_column(String(20), index=True)  # ASSOC_APP / EVENT_APP
    target_id: Mapped[str] = mapped_column(String(40), index=True)
    original_name: Mapped[str] = mapped_column(String(260))
    stored_name: Mapped[str] = mapped_column(String(260))
    mime_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AssociationApplication(Base):
    __tablename__ = "assoc_applications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    app_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)  # NA-YYYYMMDD-XXX
    applicant_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    initial_members: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    advisor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    status: Mapped[str] = mapped_column(String(40), default="待初步审批", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    prelim_reviewer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    prelim_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    prelim_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    final_reviewer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    final_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    final_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    applicant = relationship("User", foreign_keys=[applicant_user_id])

class SchoolEvent(Base):
    __tablename__ = "school_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(120))
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime, index=True)

class EventApplication(Base):
    __tablename__ = "event_applications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    app_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)  # EA-YYYYMMDD-XXX
    association_id: Mapped[int] = mapped_column(ForeignKey("associations.id"), index=True)
    applicant_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    name: Mapped[str] = mapped_column(String(120))
    theme: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    form: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)  # 比赛/晚会/讲座...
    detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expected_people: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    duration_hours: Mapped[float] = mapped_column(Float, default=2.0)
    backup_plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    venue_1: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    venue_2: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    budget: Mapped[float] = mapped_column(Float, default=0.0)
    budget_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    budget_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    need_publicity: Mapped[bool] = mapped_column(Boolean, default=False)

    safety_responsible: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    safety_plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(40), default="待活动审批", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    minister_reviewer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    minister_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    minister_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    venue_hold_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)  # 72小时预占

    association = relationship("Association")
    applicant = relationship("User", foreign_keys=[applicant_user_id])

class Notice(Base):
    __tablename__ = "notices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    association_id: Mapped[int] = mapped_column(ForeignKey("associations.id"))
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    publish_due_at: Mapped[datetime] = mapped_column(DateTime, index=True)

    association = relationship("Association")

class ApprovalRecord(Base):
    __tablename__ = "approval_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    target_type: Mapped[str] = mapped_column(String(20), index=True)  # ASSOC_APP / EVENT_APP
    target_id: Mapped[str] = mapped_column(String(40), index=True)
    action: Mapped[str] = mapped_column(String(30))  # PRELIM / FINAL / EVENT_PRELIM
    decision: Mapped[str] = mapped_column(String(60))
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    operator_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    operator_role: Mapped[str] = mapped_column(String(20))
    ip: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    operator = relationship("User")
