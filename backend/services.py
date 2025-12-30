from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, List, Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import (
    AssociationApplication, EventApplication, Association, Notice, ApprovalRecord, SchoolEvent, User
)

# === 文档中提到的：拆分“审批规则校验 / 状态更新” ===

@dataclass
class ApprovalDecision:
    decision: str
    comment: Optional[str] = None

class ApprovalService:
    def __init__(self, db: Session):
        self.db = db

    # UC001/UC002/UC003：新协会审批链
    def prelim_review_assoc(self, app: AssociationApplication, reviewer: User, decision: ApprovalDecision, ip: Optional[str]):
        if app.status != "待初步审批":
            raise HTTPException(status_code=400, detail=f"当前状态不可初审：{app.status}")

        if decision.decision not in ("通过", "初步审批不通过", "待修改"):
            raise HTTPException(status_code=400, detail="无效的初审决策")

        if decision.decision == "通过":
            app.status = "待最终审批"
        elif decision.decision == "初步审批不通过":
            app.status = "初步审批不通过"
        else:
            app.status = "待修改"

        app.prelim_reviewer_id = reviewer.id
        app.prelim_comment = decision.comment
        app.prelim_at = datetime.utcnow()

        self._log("ASSOC_APP", app.app_id, "PRELIM", decision.decision, decision.comment, reviewer, ip)

    def final_review_assoc(self, app: AssociationApplication, reviewer: User, decision: ApprovalDecision, ip: Optional[str]) -> Tuple[Association, Notice] | Tuple[None, None]:
        if app.status != "待最终审批":
            raise HTTPException(status_code=400, detail=f"当前状态不可终审：{app.status}")

        if decision.decision not in ("批准成立", "不予批准"):
            raise HTTPException(status_code=400, detail="无效的终审决策")

        app.final_reviewer_id = reviewer.id
        app.final_comment = decision.comment
        app.final_at = datetime.utcnow()

        created_assoc = None
        created_notice = None

        if decision.decision == "批准成立":
            app.status = "最终审批通过"
            # 创建协会档案，申请人为会长
            created_assoc = Association(
                name=app.name,
                type=app.type,
                description=app.description,
                status="正常",
                president_user_id=app.applicant_user_id,
            )
            self.db.add(created_assoc)
            self.db.flush()

            # 升级申请人成为会长，并绑定协会
            applicant = self.db.query(User).filter(User.id == app.applicant_user_id).first()
            if applicant:
                applicant.role = "PRESIDENT"
                applicant.association_id = created_assoc.id

            # 24h内公示：这里直接创建一条 Notice，publish_due_at=now+24h
            created_notice = Notice(
                association_id=created_assoc.id,
                title=f"新协会成立公示：{created_assoc.name}",
                content=f"经审批，{created_assoc.name} 已批准成立，现予以公示。",
                publish_due_at=datetime.utcnow() + timedelta(hours=24),
            )
            self.db.add(created_notice)
        else:
            app.status = "最终审批不通过"

        self._log("ASSOC_APP", app.app_id, "FINAL", decision.decision, decision.comment, reviewer, ip)

        return created_assoc, created_notice

    # UC004/UC005：大型活动审批
    def prelim_review_event(self, app: EventApplication, reviewer: User, decision: ApprovalDecision, ip: Optional[str]):
        if app.status != "待活动审批":
            raise HTTPException(status_code=400, detail=f"当前状态不可初审：{app.status}")

        if decision.decision not in ("批准", "提交老师审批", "不批准", "初审通过"):
            raise HTTPException(status_code=400, detail="无效的活动审批决策")

        # 规则：预算>2000不能直接“批准”，必须提交老师审批（文档中描述高预算/高风险需上报）
        if decision.decision == "批准" and app.budget > 2000:
            raise HTTPException(status_code=400, detail="预算超过2000元的活动不能直接批准，请选择“提交老师审批”")

        if decision.decision == "批准":
            app.status = "活动初审通过"
        elif decision.decision == "提交老师审批":
            app.status = "待老师审批"
        else:
            app.status = "活动初审不通过"

        app.minister_reviewer_id = reviewer.id
        app.minister_comment = decision.comment
        app.minister_at = datetime.utcnow()

        # 场地预占 72小时（审批通过或提交老师审批时）
        if app.status in ("活动初审通过", "待老师审批"):
            app.venue_hold_until = datetime.utcnow() + timedelta(hours=72)

        self._log("EVENT_APP", app.app_id, "EVENT_PRELIM", decision.decision, decision.comment, reviewer, ip)

    def check_school_event_conflict(self, start_at: datetime, duration_hours: float) -> List[SchoolEvent]:
        end_at = start_at + timedelta(hours=duration_hours)
        q = self.db.query(SchoolEvent).filter(SchoolEvent.start_at < end_at, SchoolEvent.end_at > start_at)
        return q.all()

    def _log(self, target_type: str, target_id: str, action: str, decision: str, comment: Optional[str], reviewer: User, ip: Optional[str]):
        rec = ApprovalRecord(
            target_type=target_type,
            target_id=target_id,
            action=action,
            decision=decision,
            comment=comment,
            operator_user_id=reviewer.id,
            operator_role=reviewer.role,
            ip=ip,
        )
        self.db.add(rec)

class StatusManager:
    """预留：如果后续你们要扩展 RBAC / 自动释放预占场地，可集中放这类状态维护逻辑。"""
    pass
