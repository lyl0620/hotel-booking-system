# 酒店客房预订管理系统（Django 全栈版）

> 技术栈：Django 5.2 + Django REST Framework 3.18 + SimpleJWT + Bootstrap 5 + MySQL 8.0

一个面向中小型酒店的客房预订与前台运营管理系统。系统采用前后端分离结构：后端提供 REST API 与 JWT 认证，前端为 Bootstrap 5 页面，覆盖「游客浏览 → 用户预订 → 在线支付 → 前台入住 → 退房结算」的完整业务流程。

---

## 界面预览

| 用户端首页 | 客房列表（按日期筛选空闲房） |
|:--:|:--:|
| ![首页](docs/images/home.png) | ![客房列表](docs/images/rooms.png) |

| 管理端登录 | 数据模型（ER 图） |
|:--:|:--:|
| ![管理端登录](docs/images/admin_login.png) | ![ER 图](docs/images/er_diagram.png) |

---

## 一、功能特性

### 1.1 用户端（7 个页面）

| 模块 | 功能 |
|---|---|
| 首页 | 酒店实景横幅、精选房型（含封面图）、热门客房推荐、酒店环境图集 |
| 注册 / 登录 | 用户名 + 密码注册，JWT 登录（access 2 小时 / refresh 7 天，自动刷新） |
| 客房列表 | 按房型、价格区间、入住日期筛选；日期筛选自动排除已被占用的房间 |
| 在线预订 | 选择客房与日期，自动计算晚数与总价，下单后进入待支付状态 |
| 我的订单 | 订单列表与明细、按状态筛选、在线支付、取消预订（已支付自动退款） |
| 个人资料 | 查看与修改真实姓名、手机号、邮箱 |

### 1.2 管理员端（7 个页面）

| 模块 | 功能 |
|---|---|
| 登录 | 独立入口，校验 `is_admin`，普通账号无法进入后台 |
| 仪表盘 | 营业额、订单量、入住率、房型营收统计 + Chart.js 图表 + 最近订单 |
| 房型 / 客房管理 | 房型增删改查（含封面缩略图）、客房增删改查、客房图片上传与主图设置 |
| 订单管理 | 全量订单查询、状态 / 日期筛选、订单详情、办理入住、退房结算 |
| 用户管理 | 用户列表、关键字搜索、资料与账号状态维护 |
| 支付记录 | 支付流水查询、按状态（成功 / 已退款）筛选 |
| 操作日志 | 管理端关键写操作自动留痕，按动作类型筛选 |

### 1.3 核心业务机制

- **订单状态机**：`待支付 → 已支付 → 已入住 → 已完成`，分支状态 `已取消 / 已退款`，非法流转一律拒绝。
- **预订冲突检测**：`select_for_update()` 行锁 + `[check_in, check_out)` 左闭右开区间重叠判断，避免同一客房被重复预订，同时允许「上一位客人退房当天、下一位客人入住」。
- **事务保证**：下单、支付、取消退款、入住登记、退房结算均在 `transaction.atomic()` 中完成。
- **自动计价与结算**：下单按房型单价 × 晚数计价；退房按实际入住晚数重算金额（不足一晚按一晚计）。
- **权限隔离**：DRF 默认 `IsAuthenticated`；管理接口统一「已登录 + `is_admin=True`」双校验；用户只能操作自己的订单。
- **操作留痕**：管理端写操作自动写入 `operations_operationlog`。

---

## 二、技术栈

| 类别 | 技术 / 版本 |
|---|---|
| 后端框架 | Django 5.2.18、Django REST Framework 3.18.3 |
| 认证 | djangorestframework-simplejwt 5.5.1（JWT Access / Refresh） |
| 数据库 | MySQL 8.0.25（utf8mb4），驱动 PyMySQL 1.2.3 |
| 前端 | Bootstrap 5（CDN）、原生 JavaScript、Chart.js |
| 图片处理 | Pillow 13.0.0 |
| 运行环境 | Python 3.11+（实测 3.13 亦可） |

---

## 三、目录结构

```
hotel-booking-system/
├── manage.py                     # Django 命令行入口
├── requirements.txt              # 依赖清单
├── 启动系统.bat                    # 本机启动（127.0.0.1）
├── 启动系统-局域网.bat             # 局域网共享（0.0.0.0 + 自动显示内网 IP）
├── 启动系统-公网链接.bat           # 公网临时链接（cloudflared 隧道）
├── hotel_manage/                 # 项目配置
│   ├── settings.py               # MySQL、DRF、JWT、静态/媒体、中文时区
│   ├── urls.py                   # API 路由汇总 + 14 个页面路由
│   └── views.py                  # 页面渲染视图
├── users/                        # 用户与认证
│   ├── models.py                 # User（扩展 real_name/phone/avatar/is_admin）
│   ├── serializers.py            # 注册 / 用户信息序列化器
│   ├── views.py                  # 注册、登录、资料、用户管理
│   ├── permissions.py            # 自定义 IsAdminUser
│   └── tests.py                  # 21 项测试
├── rooms/                        # 房型与客房
│   ├── models.py                 # RoomType / Room / RoomImage
│   ├── views.py                  # 客房查询、空闲房查询、房型客房图片管理
│   └── tests.py                  # 32 项测试
├── bookings/                     # 预订、入住、退房、统计
│   ├── models.py                 # Booking / BookingDetail / CheckIn
│   ├── views.py                  # 下单、我的订单、取消、入住、退房、仪表盘
│   └── tests.py                  # 44 项测试
├── payments/                     # 支付
│   ├── models.py                 # Payment
│   ├── views.py                  # 模拟支付、支付记录
│   └── tests.py                  # 12 项测试
├── operations/                   # 操作日志
│   ├── models.py                 # OperationLog
│   ├── views.py                  # log_operation() + 日志查询
│   └── tests.py                  # 9 项测试
├── templates/                    # 14 个 Bootstrap 5 页面
│   ├── base.html / user/*.html
│   └── admin/*.html
├── static/                       # CSS / JS（api 封装、页面逻辑）/ img（酒店实景图）
├── media/                        # 房型封面（room_types）与客房图片（room_images）
├── scripts/
│   ├── init_data.py              # 幂等初始化演示数据
│   ├── prepare_images.py         # 图片裁水印、压缩并输出到 media/static
│   ├── attach_images.py          # 把图片关联到房型与客房（幂等）
│   ├── gen_bats.py               # 生成三个 .bat（GBK + CRLF）
│   ├── download_cloudflared.bat  # 下载隧道客户端（内置国内镜像）
│   ├── bin/cloudflared.exe       # 内网穿透客户端，公网链接脚本依赖
│   └── verify_api.py             # API 冒烟验证脚本
└── docs/                         # 交付文档
    ├── 需求分析文档.md
    ├── 系统设计文档.md
    ├── 系统测试报告.md
    ├── 部署说明.md
    ├── 对外访问说明.md            # 局域网共享 / 公网链接 / 云服务器部署
    ├── 毕业综合实践报告.md / .docx   # 报告文稿与 Word 成品
    ├── 答辩PPT大纲.md
    ├── er_diagram.md / er_diagram.png
    └── module_diagram.md / module_diagram.png
```

---

## 四、快速开始

### 4.1 环境准备

```bash
# 1. 安装依赖（建议使用虚拟环境）
pip install -r requirements.txt

# 2. 创建数据库（MySQL 8.0，默认 root/root）
mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS hotel_manage_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```

> 数据库账号密码可通过项目根目录的 `.env` 覆盖（参考 `.env.example` 复制一份），
> 不建 `.env` 时使用 `settings.py` 中的本地开发默认值（`root/root`）。

### 4.2 初始化与启动

```bash
# 3. 执行数据库迁移
python manage.py migrate

# 4. 初始化演示数据（幂等，可重复执行）
python manage.py shell < scripts/init_data.py
# 或：python scripts/init_data.py

# 5. 启动开发服务器
python manage.py runserver 0.0.0.0:8000
```

**Windows 一键启动**（项目根目录，三个脚本按场景选）：

| 脚本 | 用途 | 访问地址 |
|---|---|---|
| `启动系统.bat` | 只给自己用 | `http://127.0.0.1:8000` |
| `启动系统-局域网.bat` | 同一 WiFi 下的其他人访问 | 脚本窗口会显示 `http://<内网IP>:8000` |
| `启动系统-公网链接.bat` | 发给任何人（跨网络） | 脚本窗口会显示 `https://xxx.trycloudflare.com` |

三个脚本都会自动切到项目目录、用已装好依赖的解释器启动，并打开浏览器（关闭窗口即停止服务）。
公网链接的实现原理、防火墙排查、云服务器部署等细节见 **[docs/对外访问说明.md](docs/对外访问说明.md)**。

启动后访问：

- 用户端首页：<http://127.0.0.1:8000/>
- 管理员登录：<http://127.0.0.1:8000/admin/login/>

### 4.3 演示账号

| 角色 | 用户名 | 密码 | 入口 |
|---|---|---|---|
| 系统管理员 | `admin` | `admin123` | /admin/login/ |
| 普通用户 | `test01` | `test123456` | /login/ |
| 普通用户 | `test02` | `test123456` | /login/ |

> 以上为演示数据，由 `scripts/init_data.py` 创建，密码仅为方便本地试跑。若把本系统部署到公网，
> 请先修改管理员密码或重新生成演示数据。

演示数据包含 3 种房型（单人间 ¥158 / 标准间 ¥268 / 豪华间 ¥468）与 14 间客房。

---

## 五、测试

```bash
# 全量单元测试（124 项）
python manage.py test

# 分应用运行
python manage.py test users rooms bookings payments operations

# 查看详细用例名
python manage.py test -v 2
```

| 应用 | 用例数 | 覆盖范围 |
|---|---|---|
| users | 21 | 注册、登录、JWT 刷新、资料修改、用户管理、越权拦截 |
| rooms | 32 | 客房/空闲房查询、日期筛选、房型客房增删改、图片上传、权限 |
| bookings | 50 | 下单计价、日期冲突、订单隔离、取消退款、入住、退房结算、统计、联系人信息 |
| payments | 12 | 模拟支付、重复支付、越权支付、支付记录筛选 |
| operations | 9 | 日志写入、日志查询、动作筛选、排序、权限 |
| **合计** | **124** | 全部通过（`OK`） |

测试使用独立库 `test_hotel_manage_db`，不会污染开发库数据。

---

## 六、API 概览

所有接口以 `/api/` 为前缀，认证方式为 `Authorization: Bearer <access_token>`。

| 分组 | 代表接口 | 说明 |
|---|---|---|
| 认证 | `POST /api/auth/register/`、`POST /api/auth/login/`、`POST /api/auth/refresh/` | 注册、登录、刷新令牌 |
| 用户 | `GET/PUT /api/my/profile/`、`GET /api/admin/users/` | 个人资料、用户管理 |
| 客房 | `GET /api/rooms/list/`、`GET /api/rooms/available/` | 客房列表、空闲房查询 |
| 预订 | `POST /api/bookings/create/`、`GET /api/my/bookings/` | 下单、我的订单 |
| 支付 | `POST /api/payments/pay/` | 模拟支付 |
| 运营 | `POST /api/admin/check-ins/`、`POST /api/admin/check-ins/<pk>/checkout/` | 入住登记、退房结算 |
| 统计 | `GET /api/admin/dashboard/stats/` | 仪表盘数据 |

完整接口清单（28 条路由）见 [docs/系统设计文档.md](docs/系统设计文档.md) 第 5 节。

---

## 七、文档索引

| 文档 | 内容 |
|---|---|
| [docs/交付清单.md](docs/交付清单.md) | 交付物总览、验收核对表、运行三步、本轮修复记录 |
| [docs/需求分析文档.md](docs/需求分析文档.md) | 项目背景、可行性、角色与用例、功能/非功能需求 |
| [docs/系统设计文档.md](docs/系统设计文档.md) | 架构、数据库表结构、API 清单、核心机制设计 |
| [docs/系统测试报告.md](docs/系统测试报告.md) | 测试环境、用例设计与执行结果、缺陷记录 |
| [docs/部署说明.md](docs/部署说明.md) | 开发/生产部署步骤、常见问题排查 |
| [docs/对外访问说明.md](docs/对外访问说明.md) | 让别人通过链接打开系统：局域网共享、公网临时链接、云服务器部署 |
| [docs/er_diagram.md](docs/er_diagram.md) | E-R 关系图（Mermaid + PNG） |
| [docs/module_diagram.md](docs/module_diagram.md) | 系统功能模块图（Mermaid + PNG） |
| 毕业综合实践报告（Word 成品） | 封面、中英摘要、目录、五部分正文、致谢、参考文献、附录；交付包内位于「02 设计报告」 |
| [docs/答辩PPT大纲.md](docs/答辩PPT大纲.md) | 答辩演示文稿大纲 |
| [docs/交接文档.md](docs/交接文档.md) | 项目交接记录（历史） |

---

## 八、许可与说明

本项目为教学与毕业设计用途，代码可自由学习参考。生产环境部署前请务必修改 `SECRET_KEY`、关闭 `DEBUG`、更换数据库账号密码，并按 `docs/部署说明.md` 配置 Nginx 与 WSGI 服务器。
