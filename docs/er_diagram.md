# 数据库 E-R 关系图

> 对应代码：`users/models.py`、`rooms/models.py`、`bookings/models.py`、`payments/models.py`、`operations/models.py`
> 图片文件：[er_diagram.png](er_diagram.png)（由 `scripts/gen_diagrams.py` 生成）

![E-R 关系图](er_diagram.png)

---

## 1. Mermaid 源码（可粘贴到支持 Mermaid 的编辑器渲染）

```mermaid
erDiagram
    users_user ||--o{ bookings_booking : "下单"
    users_user ||--o{ bookings_checkin : "入住"
    users_user ||--o{ operations_operationlog : "操作"
    rooms_roomtype ||--o{ rooms_room : "包含"
    rooms_roomtype ||--o{ bookings_booking : "归类"
    rooms_room ||--o{ rooms_roomimage : "拥有图片"
    rooms_room ||--o{ bookings_booking : "被预订"
    bookings_booking ||--o{ bookings_bookingdetail : "明细"
    bookings_booking ||--o{ payments_payment : "支付"
    bookings_booking ||--|| bookings_checkin : "入住记录"

    users_user {
        bigint id PK
        varchar username UK "登录名"
        varchar password "PBKDF2 哈希"
        varchar real_name "真实姓名"
        varchar phone "手机号"
        varchar email "邮箱"
        tinyint is_admin "业务管理员标记"
        tinyint is_active "账号启用状态"
        datetime created_at
    }

    rooms_roomtype {
        bigint id PK
        varchar name UK "房型名称"
        decimal price_per_night "每晚价格"
        varchar bed_type "床型"
        varchar area "面积"
        int max_people "最大入住人数"
        varchar image "房型图片"
        datetime created_at
    }

    rooms_room {
        bigint id PK
        varchar room_no UK "房间号"
        bigint room_type_id FK "所属房型"
        int floor "楼层"
        varchar status "available/maintenance/disabled"
        varchar remark "备注"
        datetime created_at
    }

    rooms_roomimage {
        bigint id PK
        bigint room_id FK "所属客房"
        varchar image "图片路径"
        tinyint is_primary "是否主图"
        datetime created_at
    }

    bookings_booking {
        bigint id PK
        varchar booking_no UK "订单号"
        bigint user_id FK "下单用户"
        bigint room_id FK "预订客房"
        bigint room_type_id FK "房型"
        date check_in_date "入住日期"
        date check_out_date "退房日期"
        int nights "晚数"
        decimal total_amount "订单总额"
        varchar contact_phone "联系电话"
        smallint guests "入住人数"
        varchar remark "备注"
        varchar status "订单状态"
        datetime created_at
        datetime updated_at
    }

    bookings_bookingdetail {
        bigint id PK
        bigint booking_id FK "订单"
        bigint room_id FK "客房"
        bigint room_type_id FK "房型"
        decimal unit_price "单价快照"
        int nights "晚数"
        decimal subtotal "小计"
    }

    bookings_checkin {
        bigint id PK
        bigint booking_id FK "订单"
        bigint user_id FK "客户"
        bigint room_id FK "客房"
        datetime check_in_time "实际入住时间"
        datetime check_out_time "实际退房时间"
        int actual_nights "实际晚数"
        decimal actual_amount "实际金额"
        bigint operator_id FK "经办管理员"
        varchar status "checked_in/checked_out"
    }

    payments_payment {
        bigint id PK
        varchar payment_no UK "支付单号"
        bigint booking_id FK "订单"
        bigint user_id FK "付款人"
        decimal amount "支付金额"
        varchar method "支付方式"
        varchar status "pending/success/failed/refunded"
        varchar transaction_id "第三方交易号"
        datetime paid_at "支付时间"
        datetime refunded_at "退款时间"
    }

    operations_operationlog {
        bigint id PK
        bigint user_id FK "操作人"
        varchar action "动作类型"
        varchar target "操作对象"
        text detail "详情"
        varchar ip "客户端 IP"
        datetime created_at "操作时间"
    }
```

---

## 2. 实体关系说明

| 序号 | 关系 | 基数 | 外键 | 删除策略 | 业务含义 |
|---|---|---|---|---|---|
| 1 | 用户 — 订单 | 1 : N | `bookings_booking.user_id` | PROTECT | 一个用户可下多笔订单；有订单的用户不可删除 |
| 2 | 用户 — 入住记录 | 1 : N | `bookings_checkin.user_id` | PROTECT | 客户的历史入住档案 |
| 3 | 用户 — 操作日志 | 1 : N | `operations_operationlog.user_id` | SET NULL | 日志保留，操作人删除后置空 |
| 4 | 房型 — 客房 | 1 : N | `rooms_room.room_type_id` | PROTECT | 一个房型包含多间客房；有客房的房型不可删除 |
| 5 | 房型 — 订单 | 1 : N | `bookings_booking.room_type_id` | PROTECT | 冗余关联，用于按房型统计营收 |
| 6 | 客房 — 客房图片 | 1 : N | `rooms_roomimage.room_id` | CASCADE | 客房删除时图片一并删除 |
| 7 | 客房 — 订单 | 1 : N | `bookings_booking.room_id` | PROTECT | 有订单的客房不可删除 |
| 8 | 订单 — 订单明细 | 1 : N | `bookings_bookingdetail.booking_id` | CASCADE | 保存下单时的价格快照 |
| 9 | 订单 — 支付记录 | 1 : N | `payments_payment.booking_id` | PROTECT | 一笔订单可能多次支付尝试（失败后重试），成功流水唯一 |
| 10 | 订单 — 入住记录 | 1 : 1（业务） | `bookings_checkin.booking_id` | PROTECT | 一笔订单对应一次入住；代码层保证不重复入住 |

> 说明：数据库层 `bookings_checkin.booking_id` 为普通外键（允许一对多），业务上通过「仅已支付订单可入住、同一订单不可重复入住」的校验保证一对一语义。

---

## 3. 设计要点

1. **价格快照**：`bookings_bookingdetail.unit_price / subtotal` 与 `bookings_booking.total_amount` 保存下单时价格，房型后续调价不影响历史订单对账。
2. **状态与占用分离**：`rooms_room.status` 只表示物理状态（空闲/维修/停用），「是否被占用」由订单日期区间实时计算，避免双写不一致。
3. **保护性外键**：所有承载资金与业务流水的表均使用 `PROTECT`，杜绝误删主数据导致账目断裂。
4. **索引设计**：`idx_booking_room_dates(room_id, check_in_date, check_out_date)` 直接服务冲突检测查询；`idx_booking_user_status` 服务「我的订单」按状态筛选；`idx_room_type_status` 服务空闲房筛选。
5. **字符集**：全库 `utf8mb4`，支持中文房型名、备注与 emoji。

---

## 4. 字段完整定义

各表字段类型、长度、约束与说明详见 [系统设计文档.md](系统设计文档.md) 第 4.2 节。
