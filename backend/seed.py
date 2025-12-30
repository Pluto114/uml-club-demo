from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from db import engine, Base, SessionLocal
from models import User, SchoolEvent, Association
from auth import hash_password

def init_db():
    Base.metadata.create_all(bind=engine)

def seed_data():
    db: Session = SessionLocal()
    try:
        # users
        if not db.query(User).first():
            users = [
                User(username="member1", password_hash=hash_password("123456"), role="MEMBER"),
                User(username="president1", password_hash=hash_password("123456"), role="PRESIDENT"),
                User(username="minister1", password_hash=hash_password("123456"), role="MINISTER"),
                User(username="teacher1", password_hash=hash_password("123456"), role="TEACHER"),
            ]
            db.add_all(users)
            db.flush()

            # 给 president1 一个默认协会（状态“正常”），满足 UC004 前置条件
            assoc = Association(
                name="示例协会",
                type="学术类",
                description="用于演示的大作业样例协会",
                status="正常",
                president_user_id=users[1].id,
            )
            db.add(assoc)
            db.flush()
            users[1].association_id = assoc.id

        # school events (用于“活动日期不得与学校重大活动冲突”校验)
        if not db.query(SchoolEvent).first():
            now = datetime.utcnow()
            school_events = [
                SchoolEvent(
                    title="校运动会",
                    start_at=now + timedelta(days=7),
                    end_at=now + timedelta(days=7, hours=8),
                ),
                SchoolEvent(
                    title="期末考试周宣讲",
                    start_at=now + timedelta(days=20),
                    end_at=now + timedelta(days=20, hours=3),
                ),
            ]
            db.add_all(school_events)

        db.commit()
    finally:
        db.close()

if __name__ == "__main__":
    init_db()
    seed_data()
    print("DB initialized & seeded.")
