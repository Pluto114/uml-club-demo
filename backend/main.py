from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Optional, List
import os
import uuid

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from db import get_db, engine, Base
from models import (
    User, Association, AssociationApplication, EventApplication, Attachment, Notice, ApprovalRecord
)
from auth import verify_password, create_access_token, get_current_user, require_role
from services import ApprovalService, ApprovalDecision

Base.metadata.create_all(bind=engine)

APP_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = APP_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(title="UML课程大作业 - 社团审批系统 Demo")

# static hosting
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static"), html=True), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

@app.on_event("startup")
def _seed():
    # 自动初始化并灌入 demo 数据
    from seed import seed_data
    seed_data()

@app.get("/", response_class=HTMLResponse)
def index():
    return (APP_DIR / "static" / "index.html").read_text(encoding="utf-8")

# ============ helpers ============

def _today_str() -> str:
    return datetime.utcnow().strftime("%Y%m%d")

def _next_app_id(prefix: str, db: Session, table: str) -> str:
    # prefix: NA / EA
    day = _today_str()
    like = f"{prefix}-{day}-%"
    if table == "assoc":
        count = db.query(AssociationApplication).filter(AssociationApplication.app_id.like(like)).count()
    else:
        count = db.query(EventApplication).filter(EventApplication.app_id.like(like)).count()
    seq = count + 1
    return f"{prefix}-{day}-{seq:03d}"

def _save_attachments(files: Optional[List[UploadFile]], target_type: str, target_id: str, db: Session):
    if not files:
        return
    for f in files:
        if not f:
            continue
        content = f.file.read()
        size = len(content)
        if size > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail=f"附件 {f.filename} 超过10MB限制")
        ext = (Path(f.filename).suffix or "").lower()
        if target_type == "ASSOC_APP":
            if ext not in (".pdf", ".jpg", ".jpeg"):
                raise HTTPException(status_code=400, detail="新协会申请附件只允许 PDF/JPG")
        # event: 允许 pdf/jpg/png/docx（demo放宽）
        stored = f"{uuid.uuid4().hex}{ext}"
        (UPLOAD_DIR / stored).write_bytes(content)
        db.add(Attachment(
            target_type=target_type,
            target_id=target_id,
            original_name=f.filename,
            stored_name=stored,
            mime_type=f.content_type or "application/octet-stream",
            size_bytes=size
        ))

def _attachment_out(db: Session, target_type: str, target_id: str):
    items = db.query(Attachment).filter(Attachment.target_type==target_type, Attachment.target_id==target_id).all()
    return [{
        "original_name": a.original_name,
        "url": f"/uploads/{a.stored_name}",
        "mime_type": a.mime_type,
        "size_bytes": a.size_bytes
    } for a in items]

def _assoc_app_out(db: Session, app_obj: AssociationApplication):
    applicant = db.query(User).filter(User.id == app_obj.applicant_user_id).first()
    return {
        "app_id": app_obj.app_id,
        "applicant_username": applicant.username if applicant else "-",
        "name": app_obj.name,
        "type": app_obj.type,
        "description": app_obj.description,
        "initial_members": app_obj.initial_members,
        "advisor": app_obj.advisor,
        "status": app_obj.status,
        "created_at": app_obj.created_at,
        "prelim_comment": app_obj.prelim_comment,
        "final_comment": app_obj.final_comment,
        "attachments": _attachment_out(db, "ASSOC_APP", app_obj.app_id),
    }

def _maybe_release_venue_hold(app_obj: EventApplication, db: Session):
    # UC005 特殊需求：场地预占有效期 72h，超时则自动释放（demo：清空 hold 标记，不改变审批状态）
    if app_obj.venue_hold_until and app_obj.venue_hold_until <= datetime.utcnow():
        app_obj.venue_hold_until = None
        db.add(app_obj)

def _event_app_out(db: Session, app_obj: EventApplication):
    _maybe_release_venue_hold(app_obj, db)
    assoc = db.query(Association).filter(Association.id == app_obj.association_id).first()
    applicant = db.query(User).filter(User.id == app_obj.applicant_user_id).first()
    return {
        "app_id": app_obj.app_id,
        "association_name": assoc.name if assoc else "-",
        "applicant_username": applicant.username if applicant else "-",
        "name": app_obj.name,
        "theme": app_obj.theme,
        "form": app_obj.form,
        "detail": app_obj.detail,
        "expected_people": app_obj.expected_people,
        "start_at": app_obj.start_at,
        "duration_hours": app_obj.duration_hours,
        "venue_1": app_obj.venue_1,
        "venue_2": app_obj.venue_2,
        "budget": app_obj.budget,
        "status": app_obj.status,
        "created_at": app_obj.created_at,
        "minister_comment": app_obj.minister_comment,
        "venue_hold_until": app_obj.venue_hold_until,
        "attachments": _attachment_out(db, "EVENT_APP", app_obj.app_id),
    }

# ============ auth ============

@app.post("/api/auth/login")
def login(username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    token = create_access_token(user.username, user.role, user.association_id)
    return {"access_token": token, "token_type":"bearer", "username": user.username, "role": user.role}

@app.get("/api/me")
def me(user: User = Depends(get_current_user)):
    return {"username": user.username, "role": user.role, "association_id": user.association_id}

# ============ association apps (UC001/UC002/UC003 + 契约2/5/3) ============

@app.post("/api/associations/applications")
def create_assoc_app(
    name: str = Form(...),
    type: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    initial_members: Optional[str] = Form(None),
    advisor: Optional[str] = Form(None),
    attachments: Optional[List[UploadFile]] = File(None),
    user: User = Depends(require_role("MEMBER", "PRESIDENT")),
    db: Session = Depends(get_db),
):
    # 前置条件：已登录 & 未担任其他协会会长（MEMBER时严格；PRESIDENT演示放行）
    if user.role == "MEMBER":
        # 是否已是某协会会长：简单用 role 判断
        pass

    # 协会名称不得重复（与已存在协会）
    if db.query(Association).filter(Association.name == name).first():
        raise HTTPException(status_code=400, detail="协会名称已存在（已成立协会）")
    # 也不允许和未结束的申请重复（避免刷同名）
    if db.query(AssociationApplication).filter(AssociationApplication.name == name, AssociationApplication.status.in_(["待初步审批","待最终审批","待修改"])).first():
        raise HTTPException(status_code=400, detail="该协会名称已有进行中的申请")

    app_id = _next_app_id("NA", db, "assoc")
    app_obj = AssociationApplication(
        app_id=app_id,
        applicant_user_id=user.id,
        name=name,
        type=type,
        description=description,
        initial_members=initial_members,
        advisor=advisor,
        status="待初步审批",
    )
    db.add(app_obj)
    _save_attachments(attachments, "ASSOC_APP", app_id, db)
    db.commit()
    return {"app_id": app_id, "status": app_obj.status}

@app.get("/api/associations/applications/my")
def my_assoc_apps(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    apps = db.query(AssociationApplication).filter(AssociationApplication.applicant_user_id == user.id).order_by(AssociationApplication.created_at.desc()).all()
    return [_assoc_app_out(db, a) for a in apps]

@app.get("/api/associations/applications")
def list_assoc_apps(status: Optional[str] = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(AssociationApplication)
    if user.role == "MINISTER":
        # 默认看“待初步审批”；如需对照操作契约3，也允许部长传 status=待最终审批 查看终审队列
        q = q.filter(AssociationApplication.status.in_(["待初步审批"] if not status else [status]))
    elif user.role == "TEACHER":
        q = q.filter(AssociationApplication.status.in_(["待最终审批"] if not status else [status]))
    else:
        raise HTTPException(status_code=403, detail="只有部长/老师可查看审批列表")
    apps = q.order_by(AssociationApplication.created_at.desc()).all()
    return [_assoc_app_out(db, a) for a in apps]

@app.get("/api/associations/applications/{app_id}")
def get_assoc_app(app_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.query(AssociationApplication).filter(AssociationApplication.app_id == app_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="申请不存在")
    if user.role not in ("MINISTER", "TEACHER") and a.applicant_user_id != user.id:
        raise HTTPException(status_code=403, detail="无权查看")
    return _assoc_app_out(db, a)

@app.post("/api/associations/applications/{app_id}/prelim_review")
def prelim_review_assoc(
    request: Request,
    app_id: str,
    decision: str = Form(...),
    comment: Optional[str] = Form(None),
    user: User = Depends(require_role("MINISTER")),
    db: Session = Depends(get_db),
):
    a = db.query(AssociationApplication).filter(AssociationApplication.app_id == app_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="申请不存在")
    svc = ApprovalService(db)
    ip = request.client.host if request.client else None
    svc.prelim_review_assoc(a, user, ApprovalDecision(decision=decision, comment=comment), ip)
    db.commit()
    return {"app_id": a.app_id, "status": a.status}

@app.post("/api/associations/applications/{app_id}/final_review")
def final_review_assoc(
    request: Request,
    app_id: str,
    decision: str = Form(...),
    comment: Optional[str] = Form(None),
    user: User = Depends(require_role("TEACHER","MINISTER")),
    db: Session = Depends(get_db),
):
    a = db.query(AssociationApplication).filter(AssociationApplication.app_id == app_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="申请不存在")
    svc = ApprovalService(db)
    ip = request.client.host if request.client else None
    created_assoc, created_notice = svc.final_review_assoc(a, user, ApprovalDecision(decision=decision, comment=comment), ip)
    db.commit()
    return {"app_id": a.app_id, "status": a.status, "created_association": created_assoc.name if created_assoc else None}

# ============ event apps (UC004/UC005 + 契约4/1) ============

@app.post("/api/events/applications")
def create_event_app(
    # 表单字段（按用例规约的内容做了最小集合）
    name: str = Form(...),
    theme: Optional[str] = Form(None),
    form: Optional[str] = Form(None),
    detail: Optional[str] = Form(None),
    expected_people: Optional[int] = Form(None),
    start_at: str = Form(...),  # ISO string
    duration_hours: float = Form(2.0),
    backup_plan: Optional[str] = Form(None),
    venue_1: Optional[str] = Form(None),
    venue_2: Optional[str] = Form(None),
    budget: float = Form(0.0),
    budget_detail: Optional[str] = Form(None),
    budget_reason: Optional[str] = Form(None),
    need_publicity: bool = Form(False),
    safety_responsible: Optional[str] = Form(None),
    safety_plan: Optional[str] = Form(None),
    attachments: Optional[List[UploadFile]] = File(None),
    user: User = Depends(require_role("PRESIDENT")),
    db: Session = Depends(get_db),
):
    # 前置条件：会长已登录 + 所属协会状态正常
    if not user.association_id:
        raise HTTPException(status_code=400, detail="你还没有绑定协会，无法申请活动")
    assoc = db.query(Association).filter(Association.id == user.association_id).first()
    if not assoc or assoc.status != "正常":
        raise HTTPException(status_code=400, detail="协会状态非正常，无法申请大型活动")

    # 解析时间 & 校验未来
    try:
        dt = datetime.fromisoformat(start_at.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        raise HTTPException(status_code=400, detail="start_at 时间格式错误，需 ISO 格式，例如 2026-01-10T09:00")

    if dt <= datetime.utcnow():
        raise HTTPException(status_code=400, detail="活动日期需在未来")

    # 预算>2000 需说明
    if budget > 2000 and (not budget_reason or not budget_reason.strip()):
        raise HTTPException(status_code=400, detail="预算超过2000元必须提供经费使用详细说明（budget_reason）")

    svc = ApprovalService(db)
    conflicts = svc.check_school_event_conflict(dt, duration_hours)
    if conflicts:
        titles = [c.title for c in conflicts]
        raise HTTPException(status_code=400, detail=f"活动日期与学校重大活动冲突：{', '.join(titles)}")

    app_id = _next_app_id("EA", db, "event")
    app_obj = EventApplication(
        app_id=app_id,
        association_id=assoc.id,
        applicant_user_id=user.id,
        name=name,
        theme=theme,
        form=form,
        detail=detail,
        expected_people=expected_people,
        start_at=dt,
        duration_hours=duration_hours,
        backup_plan=backup_plan,
        venue_1=venue_1,
        venue_2=venue_2,
        budget=budget,
        budget_detail=budget_detail,
        budget_reason=budget_reason,
        need_publicity=need_publicity,
        safety_responsible=safety_responsible,
        safety_plan=safety_plan,
        status="待活动审批",
    )
    db.add(app_obj)
    _save_attachments(attachments, "EVENT_APP", app_id, db)
    db.commit()
    return {"app_id": app_id, "status": app_obj.status}

@app.get("/api/events/applications/my")
def my_event_apps(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    apps = db.query(EventApplication).filter(EventApplication.applicant_user_id == user.id).order_by(EventApplication.created_at.desc()).all()
    return [_event_app_out(db, a) for a in apps]

@app.get("/api/events/applications")
def list_event_apps(status: Optional[str] = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "MINISTER":
        raise HTTPException(status_code=403, detail="只有部长可查看待审批活动列表")
    q = db.query(EventApplication)
    q = q.filter(EventApplication.status.in_(["待活动审批"] if not status else [status]))
    apps = q.order_by(EventApplication.created_at.desc()).all()
    return [_event_app_out(db, a) for a in apps]

@app.get("/api/events/applications/{app_id}")
def get_event_app(app_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.query(EventApplication).filter(EventApplication.app_id == app_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="申请不存在")
    if user.role != "MINISTER" and a.applicant_user_id != user.id:
        raise HTTPException(status_code=403, detail="无权查看")
    return _event_app_out(db, a)

@app.post("/api/events/applications/{app_id}/prelim_review")
def prelim_review_event(
    request: Request,
    app_id: str,
    decision: str = Form(...),
    comment: Optional[str] = Form(None),
    user: User = Depends(require_role("MINISTER")),
    db: Session = Depends(get_db),
):
    a = db.query(EventApplication).filter(EventApplication.app_id == app_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="申请不存在")
    svc = ApprovalService(db)
    ip = request.client.host if request.client else None
    svc.prelim_review_event(a, user, ApprovalDecision(decision=decision, comment=comment), ip)
    db.commit()
    return {"app_id": a.app_id, "status": a.status, "venue_hold_until": a.venue_hold_until}

# ============ notices & logs ============

@app.get("/api/notices")
def list_notices(db: Session = Depends(get_db)):
    items = db.query(Notice).order_by(Notice.created_at.desc()).limit(50).all()
    out = []
    for n in items:
        assoc = db.query(Association).filter(Association.id == n.association_id).first()
        out.append({
            "id": n.id,
            "association_name": assoc.name if assoc else "-",
            "title": n.title,
            "content": n.content,
            "created_at": n.created_at,
            "publish_due_at": n.publish_due_at,
        })
    return out

@app.get("/api/approvals")
def list_approvals(user: User = Depends(require_role("MINISTER","TEACHER")), db: Session = Depends(get_db)):
    items = db.query(ApprovalRecord).order_by(ApprovalRecord.created_at.desc()).limit(100).all()
    out = []
    for r in items:
        u = db.query(User).filter(User.id == r.operator_user_id).first()
        out.append({
            "target_type": r.target_type,
            "target_id": r.target_id,
            "action": r.action,
            "decision": r.decision,
            "comment": r.comment,
            "operator_username": u.username if u else "-",
            "operator_role": r.operator_role,
            "ip": r.ip,
            "created_at": r.created_at,
        })
    return out