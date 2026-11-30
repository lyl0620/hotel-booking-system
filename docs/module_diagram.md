# 系统功能模块图

> 图片文件：[module_diagram.png](module_diagram.png)（由 `scripts/gen_diagrams.py` 生成）

![系统功能模块图](module_diagram.png)

---

## 1. 模块划分说明

系统按「前端使用角色」与「后端业务域」两条主线划分模块：

| 层级 | 模块 | 数量 | 说明 |
|---|---|---|---|
| 前端 | 用户端 | 7 个页面 | 面向游客与普通用户：浏览、预订、支付、订单管理 |
| 前端 | 管理员端 | 7 个页面 | 面向酒店工作人员：房态、订单、入住退房、用户、支付、日志 |
| 后端 | users | 1 个应用 | 用户模型、注册登录、JWT、资料、用户管理、管理员权限 |
| 后端 | rooms | 1 个应用 | 房型、客房、客房图片、空闲房查询 |
| 后端 | bookings | 1 个应用 | 订单、订单明细、入住记录、退房结算、统计 |
| 后端 | payments | 1 个应用 | 支付流水、退款状态维护 |
| 后端 | operations | 1 个应用 | 操作日志写入与查询 |

---

## 2. Mermaid 源码

```mermaid
flowchart TB
    ROOT["酒店客房预订管理系统"]

    ROOT --> U["用户端<br/>7 个页面"]
    ROOT --> A["管理员端<br/>7 个页面"]
    ROOT --> B["后端服务<br/>5 个应用 / 28 条路由"]

    U --> U1["首页展示（房型 / 热门客房）"]
    U --> U2["注册 / 登录（JWT）"]
    U --> U3["客房列表（房型 / 价格 / 日期筛选）"]
    U --> U4["空闲房查询与客房详情"]
    U --> U5["在线预订（自动计价）"]
    U --> U6["我的订单（支付 / 取消）"]
    U --> U7["个人资料维护"]

    A --> A1["管理员登录与权限校验"]
    A --> A2["仪表盘（营业额 / 入住率 / 图表）"]
    A --> A3["房型管理（增删改查）"]
    A --> A4["客房管理（含图片与主图）"]
    A --> A5["订单管理与办理入住"]
    A --> A6["退房结算与支付记录"]
    A --> A7["用户管理与操作日志"]

    B --> B1["users 用户与认证"]
    B --> B2["rooms 房型与客房"]
    B --> B3["bookings 预订 / 入住 / 统计"]
    B --> B4["payments 支付与退款"]
    B --> B5["operations 操作日志"]
    B --> B6["MySQL 数据库（9 张表）"]
    B --> B7["JWT 认证与权限隔离"]
```

---

## 3. 页面与接口对应关系

| 页面 | 路由 | 依赖的主要接口 |
|---|---|---|
| 首页 | `/` | `GET /api/rooms/list/` |
| 注册 | `/register/` | `POST /api/auth/register/` |
| 登录 | `/login/` | `POST /api/auth/login/`、`POST /api/auth/refresh/` |
| 客房列表 | `/rooms/` | `GET /api/rooms/list/`、`GET /api/rooms/available/`、`GET /api/rooms/<pk>/` |
| 填写预订 | `/booking/` | `GET /api/rooms/<pk>/`、`POST /api/bookings/create/` |
| 我的订单 | `/my-orders/` | `GET /api/my/bookings/`、`POST /api/payments/pay/`、`POST /api/my/bookings/<pk>/cancel/` |
| 个人资料 | `/profile/` | `GET/PUT /api/my/profile/` |
| 管理员登录 | `/admin/login/` | `POST /api/auth/login/` |
| 仪表盘 | `/admin/dashboard/` | `GET /api/admin/dashboard/stats/` |
| 房型客房管理 | `/admin/rooms/` | `GET/POST/PUT/DELETE /api/admin/room-types/`、`/api/admin/rooms/`、图片接口 |
| 订单管理 | `/admin/bookings/` | `GET /api/admin/bookings/`、`POST /api/admin/check-ins/`、`.../checkout/` |
| 用户管理 | `/admin/users/` | `GET /api/admin/users/`、`PUT /api/admin/users/<pk>/` |
| 支付记录 | `/admin/payments/` | `GET /api/admin/payments/` |
| 操作日志 | `/admin/logs/` | `GET /api/admin/logs/` |

---

## 4. 模块间调用关系

```
浏览器页面（templates + static/js）
        │  fetch(JSON + Bearer Token)
        ▼
hotel_manage/urls.py ──► users / rooms / bookings / payments / operations 的 urls.py
        │
        ▼
DRF 函数视图（权限校验 → 参数校验 → 事务 → 业务逻辑）
        │
        ├──► operations.log_operation()   写操作日志
        ├──► rooms.models.Room            锁行、判状态
        ├──► bookings.models.Booking      查冲突、改状态
        └──► payments.models.Payment      支付/退款
        │
        ▼
MySQL（9 张业务表）
```

依赖方向单向：`users ← rooms ← bookings ← payments`，`operations` 作为横切能力被各管理接口调用，避免循环依赖。
