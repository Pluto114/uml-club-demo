# 社团/协会审批系统（UML大作业快速实现 Demo）

对应 Word 文档里的核心用例与操作契约：
- UC001 申请新协会（协会会员/发起人）
- UC002 部长初审新协会
- UC003 老师终审新协会（批准成立/不予批准）
- UC004 会长申请大型活动
- UC005 部长初审大型活动（批准/提交老师审批/不批准）
- 审批日志记录操作者/时间/IP

> 这是为了“4小时内可跑起来+可部署”的实现：前端一个静态页面 + 后端 FastAPI + SQLite。

## 1) 本地运行（Windows/macOS/Linux）

```bash
cd uml_club_system_demo
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cd backend
uvicorn main:app --reload
```

打开： http://127.0.0.1:8000

## 2) Demo账号

| 角色 | 用户名 | 密码 |
|---|---|---|
| 协会会员 | member1 | 123456 |
| 协会会长 | president1 | 123456 |
| 社团部部长 | minister1 | 123456 |
| 社团部老师 | teacher1 | 123456 |

## 3) 部署（Render 最快）

- New → Web Service
- 选择你的 Git 仓库
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- 环境变量：
  - `JWT_SECRET`：任意随机字符串（例如 `change-me`）

部署后打开 Render 给的 URL 即可。

## 4) 项目结构

```
uml_club_system_demo/
  requirements.txt
  backend/
    main.py
    db.py
    models.py
    schemas.py
    auth.py
    services.py
    seed.py
    static/
      index.html
      app.js
      styles.css
    uploads/      # 上传附件保存目录
```

