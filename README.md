# 图书馆座位占座智能识别系统 — 完整说明文档

**版本** v1.0 · **日期** 2026-05-18 · **作者** 姬欣泽（基于毕设论文实现）

---

## 目录

1. [系统简介](#1-系统简介)
2. [目录结构](#2-目录结构)
3. [快速启动](#3-快速启动)
4. [测试账号](#4-测试账号)
5. [功能模块详解](#5-功能模块详解)
6. [数据库设计](#6-数据库设计)
7. [API 接口文档](#7-api-接口文档)
8. [业务规则详解](#8-业务规则详解)
9. [AI 模拟器说明](#9-ai-模拟器说明)
10. [代码架构说明](#10-代码架构说明)
11. [部署指南](#11-部署指南)
12. [接入真实 AI 摄像头](#12-接入真实-ai-摄像头)
13. [常见问题](#13-常见问题)

---

## 1. 系统简介

本系统是一套基于深度学习的图书馆座位占座智能识别与管理平台，解决高校图书馆"找座难""占座不坐"等核心痛点。

### 核心功能

| 角色 | 核心功能 |
|------|----------|
| **学生** | 实时查看座位状态、在线预约、扫码签到签退、查看信用积分、提交申诉 |
| **管理员** | 实时监控所有座位、处理占座预警、审核用户申诉、数据统计分析 |
| **AI 系统** | 每5秒自动检测座位状态（开发期为模拟器，生产期接真实 YOLOv8 推理） |

### 技术栈

```
后端:  Python 3.11 + FastAPI + SQLAlchemy + APScheduler
数据库: SQLite（文件 library.db，可无缝切换 MySQL）
认证:  JWT（python-jose） + bcrypt 密码哈希
实时:  WebSocket（原生 FastAPI）
前端:  原生 HTML + CSS + JavaScript（无框架，无需构建）
AI模拟: Python APScheduler 定时任务
```

---

## 2. 目录结构

```
library_system/
├── requirements.txt          # Python 依赖清单
├── start.sh                  # 一键启动脚本（Linux/Mac）
│
├── backend/
│   ├── main.py               # FastAPI 主入口，路由挂载，生命周期
│   ├── database.py           # SQLAlchemy 模型定义 + 数据库初始化 + 种子数据
│   ├── auth.py               # JWT 生成/验证，用户认证依赖项
│   ├── schemas.py            # Pydantic 请求/响应模型
│   ├── routers.py            # 所有 API 路由（认证/座位/预约/用户/统计等）
│   ├── simulator.py          # AI 状态模拟器 + 定时任务
│   ├── ws_manager.py         # WebSocket 连接管理器
│   └── library.db            # SQLite 数据库文件（首次运行自动创建）
│
└── frontend/
    ├── static/
    │   ├── css/main.css      # 全局共享样式（深色主题设计系统）
    │   └── js/shared.js      # 共享 JS（API客户端/Toast/工具函数）
    ├── student/
    │   └── index.html        # 学生端单页应用
    └── admin/
        └── index.html        # 管理员后台单页应用
```

---

## 3. 快速启动

### 方式一：一键脚本（推荐）

```bash
cd library_system
chmod +x start.sh
./start.sh
```

### 方式二：手动启动

```bash
# 进入后端目录
cd library_system/backend

# 安装依赖（第一次运行）
pip install -r ../requirements.txt

# 启动服务
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 访问地址

| 地址 | 说明 |
|------|------|
| http://localhost:8000/ | 学生端 |
| http://localhost:8000/admin | 管理员后台 |
| http://localhost:8000/docs | API Swagger 文档（可在线调试） |
| http://localhost:8000/redoc | API ReDoc 文档 |

> **首次启动**：系统自动创建数据库并写入种子数据（3栋楼、6个区域、120个座位、6个用户）

---

## 4. 测试账号

| 角色 | 学号/工号 | 密码 | 备注 |
|------|-----------|------|------|
| 管理员 | admin001 | admin123 | 陈思琪，全功能权限 |
| 学生（正常） | 225150501021 | pass1234 | 张明，积分100 |
| 学生（正常） | 225150501022 | pass1234 | 张芳，积分95 |
| 学生（正常） | 225150501023 | pass1234 | 王磊，积分97 |
| 学生（正常） | 225150501024 | pass1234 | 赵羽铜，积分98 |
| 学生（低分） | 225150501056 | pass1234 | 刘浩，积分45（预约受限） |

---

## 5. 功能模块详解

### 5.1 学生端功能

#### 首页
- 显示图书馆实时统计：总座位数、空闲座位数、当前使用率、今日预约数
- 公告通知区域
- 快捷操作入口

#### 座位查询
1. 选择楼栋（A栋/B栋/C栋）
2. 选择区域（自动联动）
3. 可按状态筛选（空闲/使用中/短暂离座/长期占座/维修中）
4. 座位网格图：颜色区分状态，带电源🔌、网络🌐图标
5. 点击空闲/短暂离座座位 → 弹出预约弹窗
6. 点击占用/维修中座位 → 提示无法预约

#### 预约弹窗
- 显示座位编号、区域、楼层、设施信息
- 选择开始/结束时间（datetime-local 控件）
- 系统自动验证：
  - 时长不超过4小时
  - 不能预约过去的时间
  - 当日预约次数不超过3次
  - 时段不与已有预约冲突
  - 座位在该时段未被他人预约

#### 我的预约
- Tab 切换：全部/待签到/使用中/已完成/已取消/未签到
- 每条记录显示：座位号、区域、开始/结束时间、签到/签退时间
- 操作按钮：
  - **待签到** → 签到按钮 + 取消按钮
  - **使用中** → 签退按钮
  - 其他状态 → 仅展示

#### 签到规则
- 预约开始时间前15分钟 ~ 开始后任意时间可签到
- 签到成功后，系统将座位状态更新为"使用中"
- 预约开始后15分钟仍未签到 → 系统自动标记为 no_show，扣10分

#### 签退
- 手动点击签退按钮
- 签退后积分 +1（完整使用奖励）
- 座位状态自动恢复为"空闲"

#### 个人中心
- **信用积分展示**：大字显示当前分数，进度条，颜色随分数变化（绿/黄/红）
- **预约权限状态**：正常/受限（显示限制截止日期）
- **积分变动记录**：最近20条，显示变动值和原因
- **违规记录**：所有历史违规，可对未申诉记录提交申诉
- **申诉流程**：填写申诉说明 → 管理员24小时内处理

---

### 5.2 管理员后台功能

#### 仪表盘
- 6个核心指标卡：总座位、空闲座位、使用率、今日预约、占座预警、注册学生
- 各区域使用率柱状图
- 今日高峰时段预测曲线（颜色区分高/中/低峰）

#### 实时监控
- 区域筛选下拉（可查看全部或单个区域）
- 座位网格图（比学生端更密，88px 方格）
- 占座预警座位（红色）有脉冲动画，视觉醒目
- 点击座位 → 详情弹窗，可直接修改状态或触发模拟占座
- WebSocket 实时更新，状态指示器显示连接状态

#### 占座预警
- 列表展示所有预警：座位号、区域、发现时间、预警时间、状态
- 待处理/已处理 Tab 快速筛选
- 一键"处理释放"：将座位恢复为空闲，标记预警为已处理
- 侧边栏预警计数徽章实时更新
- WebSocket 弹出 toast 通知新增预警

#### 预约管理
- 显示全库所有预约记录
- 实时搜索：按学号/姓名/座位号搜索
- 状态筛选
- 管理员可强制取消任意待签到或进行中的预约

#### 用户管理
- 所有用户列表：学号、姓名、角色、积分（颜色标识）、状态、限制截止日期
- 搜索用户
- **积分调整**：弹窗填写调整值（正加负减）和原因，支持任意值
- **违规记录查看**：查看该用户所有违规历史

#### 违规管理
- 所有违规记录列表
- 申诉审核：显示待处理申诉，一键通过（自动恢复积分）或驳回
- 通过申诉时系统自动：恢复扣除的积分 + 记录积分变动日志

#### 座位管理
- 添加座位：填写座位号、选择区域、勾选设施、填写摄像头编号
- 修改状态：弹窗快速切换
- 删除座位（带确认）
- 区域/状态筛选

#### 数据统计
- 各区域使用率详细表格（含进度条，高使用率变色预警）
- 违规类型分布（条形图，显示各类型占比）
- 今日高峰时段使用率曲线

---

## 6. 数据库设计

### 表关系图

```
buildings ──< areas ──< seats ──< reservations
                                        │
                                    violations
                                        │
users ──────────────────────────────> all above
      └──< credit_logs
      └──< hog_alerts (via seats)
cameras ──> areas
```

### 表详情

#### users（用户）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | 自增 |
| student_id | TEXT UNIQUE | 学号/工号 |
| name | TEXT | 姓名 |
| password_hash | TEXT | bcrypt 哈希密码 |
| role | TEXT | `student` / `admin` |
| credit_score | INTEGER | 信用积分，初始100，范围0-100 |
| is_banned | BOOLEAN | 是否处于预约限制 |
| ban_until | TEXT | 限制截止时间（ISO8601） |
| created_at | TEXT | 创建时间 |

#### seats（座位）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | |
| seat_no | TEXT | 座位号，如"东1-001" |
| area_id | INTEGER FK | 所属区域 |
| has_power | BOOLEAN | 有无电源插座 |
| has_network | BOOLEAN | 有无网络接口 |
| status | TEXT | 见下表 |
| last_updated | TEXT | 最后状态更新时间 |
| camera_id | TEXT | 关联摄像头编号 |

**座位状态枚举：**
| 值 | 含义 | 触发方式 |
|----|------|----------|
| `idle` | 空闲 | AI检测无人无物 / 签退 / 管理员释放 |
| `occupied` | 使用中 | AI检测有人 / 签到成功 |
| `temp_leave` | 短暂离座 | AI检测有物无人，计时开始 |
| `hogging` | 长期占座 | temp_leave 超15分钟 |
| `maintenance` | 维修中 | 管理员手动设置 |

#### reservations（预约）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | |
| user_id | INTEGER FK | 预约用户 |
| seat_id | INTEGER FK | 座位 |
| start_time | TEXT | 预约开始时间 |
| end_time | TEXT | 预约结束时间 |
| status | TEXT | pending/active/completed/cancelled/no_show |
| checkin_time | TEXT | 实际签到时间 |
| checkout_time | TEXT | 实际签退时间 |
| created_at | TEXT | 创建时间 |

#### violations（违规）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | |
| user_id | INTEGER FK | 违规用户 |
| reservation_id | INTEGER FK | 关联预约（可为空） |
| type | TEXT | `no_show` / `hogging` / `early_leave` |
| description | TEXT | 违规描述 |
| credit_deducted | INTEGER | 扣减积分数（默认10） |
| created_at | TEXT | |
| appealed | BOOLEAN | 是否已申诉 |
| appeal_result | TEXT | `pending` / `approved` / `rejected` |
| appeal_note | TEXT | 申诉说明 |

---

## 7. API 接口文档

### 通用格式

所有接口返回 JSON，错误时：
```json
{ "detail": "错误描述" }
```

认证方式：在 HTTP Header 中携带：
```
Authorization: Bearer <JWT_TOKEN>
```

### 7.1 认证

```
POST /api/auth/login
请求: { "student_id": "225150501021", "password": "pass1234" }
响应: { "access_token": "...", "token_type": "bearer", "role": "student", "name": "张明", "student_id": "..." }

GET /api/auth/me
响应: 当前用户完整信息
```

### 7.2 楼栋/区域

```
GET /api/buildings                    → 所有楼栋列表
GET /api/areas?building_id=1          → 指定楼栋的区域列表（building_id 可选）
```

### 7.3 座位

```
GET  /api/seats?area_id=1&status=idle → 座位列表（两个参数均可选）
GET  /api/seats/{id}                  → 单个座位详情
PUT  /api/seats/{id}/status           → 【管理员】修改状态，body: { "status": "idle" }
POST /api/seats                       → 【管理员】创建座位
DELETE /api/seats/{id}                → 【管理员】删除座位
```

### 7.4 预约

```
GET    /api/reservations?status=pending   → 预约列表（学生看自己，管理员看全部）
POST   /api/reservations                  → 创建预约
       body: { "seat_id": 1, "start_time": "2026-05-20T09:00:00", "end_time": "2026-05-20T11:00:00" }
DELETE /api/reservations/{id}             → 取消预约
POST   /api/reservations/{id}/checkin    → 签到
POST   /api/reservations/{id}/checkout   → 签退
GET    /api/reservations/available/slots?seat_id=1&date=2026-05-20 → 已占用时段
```

### 7.5 用户与积分

```
GET /api/users                        → 【管理员】所有用户列表
GET /api/users/me/credit              → 我的积分详情（含变动记录和违规）
PUT /api/users/{id}/credit            → 【管理员】调整积分
    body: { "delta": -10, "reason": "违规扣分" }
GET /api/users/{id}/violations        → 【管理员】查看用户违规
```

### 7.6 违规与申诉

```
GET  /api/violations                  → 【管理员】所有违规记录
POST /api/violations/{id}/appeal      → 提交申诉，body: { "appeal_note": "说明..." }
PUT  /api/violations/{id}/appeal      → 【管理员】审核申诉
     body: { "result": "approved", "note": "审核说明" }
```

### 7.7 占座预警

```
GET  /api/alerts?status=active        → 预警列表（status 可选：active/resolved）
POST /api/alerts/{id}/resolve         → 【管理员】处理预警（释放座位）
POST /api/alerts/simulate?seat_id=1   → 【管理员】模拟触发占座预警（测试用）
```

### 7.8 统计

```
GET /api/stats/overview               → 首页概览统计
GET /api/stats/usage                  → 各区域使用率
GET /api/stats/violations             → 违规类型分布
GET /api/stats/peak                   → 高峰时段预测数据
```

### 7.9 WebSocket

```
ws://localhost:8000/ws/seats          → 座位状态变更推送
ws://localhost:8000/ws/alerts         → 占座预警推送
```

座位更新消息格式：
```json
{ "type": "seat_update", "seat_id": 5, "status": "hogging", "seat_no": "东1-005", "timestamp": "..." }
```

预警消息格式：
```json
{ "type": "hog_alert", "alert_id": 3, "seat_no": "东1-005", "area_name": "东阅览室", "timestamp": "..." }
```

---

## 8. 业务规则详解

### 8.1 预约约束

```
每日预约次数上限:    3次（同一自然日，status != cancelled 的预约）
单次时长上限:       4小时
签到等待时间:       预约开始后 15 分钟内必须签到，否则自动标记 no_show
提前签到:          预约开始前 15 分钟可签到
免责取消:          预约开始前 1 小时取消不扣分
时段冲突:          同一用户 / 同一座位的时段不得重叠
```

### 8.2 信用积分机制

| 事件 | 积分变动 |
|------|----------|
| 完整流程（预约→签到→签退） | +1 |
| 预约未签到（no_show） | -10 |
| 占座超时被系统释放 | -10 |
| 申诉通过（误判撤销） | 恢复原扣分 |
| 管理员手动调整 | 任意值 |
| 每月1日重置 | 重置为100 |

**预约权限限制表：**
| 积分区间 | 限制天数 |
|----------|----------|
| ≥ 80 | 无限制 |
| 60 ~ 79 | 7天 |
| 40 ~ 59 | 30天 |
| < 40 | 90天 |

积分变化后系统立即重新计算 ban_until 并更新 is_banned 状态。

### 8.3 占座判定流程

```
摄像头检测（每5秒）
    ↓
有人在座 → status = occupied
    ↓
无人但有物 → status = temp_leave，开始计时
    ↓
temp_leave 超过15分钟 → status = hogging，创建 hog_alert
    ↓
系统发送通知给用户（站内消息/预警列表可见）
    ↓
再等3分钟未处理 → 模拟器自动恢复 idle（生产环境由管理员确认）
    ↓
记录违规，扣除10分，更新 ban_until
```

### 8.4 申诉流程

```
用户在个人中心找到违规记录 → 点击"提交申诉"
    ↓
填写申诉说明 → POST /api/violations/{id}/appeal
    ↓
管理员在后台"违规管理"看到 appeal_result=pending 的记录
    ↓
审核通过：PUT /api/violations/{id}/appeal { result: "approved" }
  → 自动执行：credit_score += credit_deducted（恢复积分）
  → 写入 credit_logs
    ↓
审核驳回：result = "rejected"，积分不变
```

---

## 9. AI 模拟器说明

文件：`backend/simulator.py`

系统运行时有两个定时任务：

### 9.1 座位状态模拟（每5秒）

```python
# 逻辑摘要：
idle      → 5% 概率 → occupied      （有人坐下）
occupied  → 3% 概率 → temp_leave    （暂时离开）
          → 1% 概率 → idle          （离开）
temp_leave→ 15% 概率 → occupied     （回来了）
          → 离座 ≥ 15分钟 → hogging + 创建预警
hogging   → 8% 概率 → idle          （问题解决）
```

### 9.2 预约超时检查（每分钟）

- 查找 `status=pending` 且 `start_time + 15分钟 < now` 的预约
- 标记为 `no_show`，扣10分，写违规记录

### 9.3 月度积分重置（每月1日 0点）

- 所有学生积分重置为100
- 解除所有预约限制
- 写积分日志

---

## 10. 代码架构说明

### 后端文件职责

```
main.py        路由注册、CORS、静态文件挂载、WebSocket端点、生命周期钩子
database.py    所有 ORM 模型，数据库引擎，get_db 依赖项，种子数据
auth.py        JWT 编解码，密码工具，get_current_user/require_admin 依赖项
schemas.py     所有 Pydantic 模型（请求/响应 DTO）
routers.py     所有 HTTP 路由（7个 router，按业务域分组）
simulator.py   APScheduler 定时任务，AI 模拟逻辑，积分扣减辅助函数
ws_manager.py  WebSocket 连接池，broadcast 方法
```

### 前端文件职责

```
static/css/main.css   CSS 变量设计系统（深色主题），所有共用组件样式
static/js/shared.js   API 调用封装（GET/POST/PUT/DEL），Toast，Badge渲染，时间格式化
student/index.html    学生端 SPA：登录+首页+座位查询+我的预约+个人中心（所有页面在一个文件内）
admin/index.html      管理后台 SPA：登录+仪表盘+监控+预警+各管理模块（所有页面在一个文件内）
```

### 关键设计模式

**依赖注入（FastAPI Depends）：**
```python
# 每个需要登录的接口
async def my_endpoint(current_user: User = Depends(get_current_user)):
    ...

# 需要管理员权限的接口
async def admin_endpoint(admin: User = Depends(require_admin)):
    ...
```

**单页应用路由（纯 JS）：**
```javascript
function showPage(name) {
  ['home','seats','my-res','profile'].forEach(p => {
    document.getElementById('page-' + p).style.display = p === name ? 'block' : 'none';
  });
  // 按需加载数据
  if (name === 'home') loadHomeStats();
}
```

**积分修改统一入口：**
所有修改积分的操作都通过 `_deduct_credit()` / `_add_credit()` 函数，确保：
1. 同时写入 `credit_logs`
2. 自动重新计算 `ban_until` 和 `is_banned`

---

## 11. 部署指南

### 11.1 本地开发（当前配置）

```bash
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
`--reload` 参数使代码改动自动热更新。

### 11.2 生产部署（Linux 服务器）

**方式 A：systemd 服务**

创建 `/etc/systemd/system/library.service`：
```ini
[Unit]
Description=Library Seat System
After=network.target

[Service]
Type=simple
User=www
WorkingDirectory=/opt/library_system/backend
ExecStart=/opt/library_system/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 --workers 2
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable library
sudo systemctl start library
sudo systemctl status library
```

**方式 B：Nginx 反向代理（推荐用于生产）**

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;    # WebSocket 支持
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### 11.3 切换到 MySQL

1. 安装驱动：`pip install PyMySQL`
2. 修改 `database.py` 第5行：
```python
# 将
DATABASE_URL = "sqlite:///./library.db"
# 改为
DATABASE_URL = "mysql+pymysql://用户名:密码@localhost:3306/library_db"
```
3. 创建 MySQL 数据库：`CREATE DATABASE library_db CHARACTER SET utf8mb4;`
4. 重新运行，ORM 自动建表

---

## 12. 接入真实 AI 摄像头

当需要将模拟器替换为真实 YOLOv8 推理时，修改 `simulator.py`：

```python
# 替换 tick_seat_simulation 函数中的随机逻辑
# 改为调用 YOLOv8 推理服务的 HTTP 接口

import requests

def tick_seat_simulation():
    db = SessionLocal()
    try:
        # 调用边缘设备推理服务
        response = requests.get("http://jetson-nano:5000/api/detections", timeout=3)
        detections = response.json()  # [{camera_id, seat_id, status}, ...]

        for det in detections:
            seat = db.query(Seat).filter(Seat.camera_id == det['camera_id']).first()
            if seat and seat.status != det['status']:
                seat.status = det['status']
                seat.last_updated = datetime.now().isoformat()
                # ... 占座计时逻辑保持不变

        db.commit()
    finally:
        db.close()
```

边缘设备（Jetson Nano）需运行一个 Flask/FastAPI 服务，暴露 `/api/detections` 接口，返回各摄像头的检测结果。

---

## 13. 常见问题

**Q: 首次启动没有数据？**
A: 检查 `backend/` 目录下是否生成了 `library.db`。如果数据库已存在但为空，删除 `library.db` 重新启动。

**Q: 登录报 401 但账号密码正确？**
A: bcrypt 可能未正确安装。运行 `pip install bcrypt==4.0.1`。

**Q: 前端显示"无法连接"？**
A: 确认后端服务已启动在 8000 端口。检查 `shared.js` 第1行的 `API` 地址是否正确。

**Q: WebSocket 连接失败？**
A: 本地开发时确保访问 `http://localhost:8000`（不要用 IP 地址），WebSocket 使用 `ws://localhost:8000`。

**Q: 座位状态不自动更新？**
A: 模拟器每5秒更新一次，前端需要手动刷新（点击"刷新"按钮）或依赖 WebSocket 推送。确认 WebSocket 已连接（监控页面右上角显示"已连接"）。

**Q: 怎么重置数据库？**
A: 停止服务，删除 `backend/library.db`，重新启动。系统会自动重新建表和填充种子数据。

**Q: API 文档在哪？**
A: 启动后访问 http://localhost:8000/docs，可在线查看所有接口并直接测试（需要先调 `/api/auth/login` 获取 token，点击右上角"Authorize"填入）。

---

## 附录：种子数据说明

系统启动时自动写入以下测试数据：

| 数据类型 | 数量 | 说明 |
|----------|------|------|
| 楼栋 | 3 | A栋/B栋/C栋 |
| 区域 | 6 | 每栋2个区域（1-2楼各一） |
| 座位 | 120 | 每区域20个，随机分配电源/网络/状态 |
| 摄像头 | 6 | 每区域1个，全部在线 |
| 用户 | 6 | 1管理员 + 5学生 |
| 违规记录 | 3 | 预设部分学生的违规历史 |
| 积分日志 | 3 | 对应违规的扣分记录 |
