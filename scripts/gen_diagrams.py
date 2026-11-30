"""
生成交付文档所需的示意图
1) docs/er_diagram.png      —— 数据库 E-R 关系图（9 张业务表）
2) docs/module_diagram.png  —— 系统功能模块图

依赖：matplotlib（仅生成图片时使用，不属于 Web 运行依赖）
用法：python scripts/gen_diagrams.py
"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS_DIR = os.path.join(BASE_DIR, 'docs')

# 全局中文字体
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'SimSun', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 主题色（与前端 CSS 一致：深蓝 + 金色）
NAVY = '#1e3a5f'
GOLD = '#c9a227'
LIGHT_BLUE = '#e8eef6'
LIGHT_GOLD = '#faf5e3'
GREY = '#6b7280'


# ============================================================
# 一、E-R 关系图
# ============================================================
def draw_entity(ax, x, y, w, table, cn, fields, color=NAVY):
    """绘制单个实体（表）：表头 + 字段列表（高度按字段数自动计算）"""
    header_h = 4.0
    h = 10 + 1.55 * len(fields)
    # 表体
    ax.add_patch(Rectangle((x, y), w, h, facecolor='white', edgecolor=color, linewidth=1.2, zorder=2))
    # 表头
    ax.add_patch(Rectangle((x, y + h - header_h), w, header_h, facecolor=color, edgecolor=color, linewidth=1.2, zorder=3))
    ax.text(x + w / 2, y + h - header_h / 2, cn, ha='center', va='center',
            color='white', fontsize=9.5, fontweight='bold', zorder=4)
    ax.text(x + w / 2, y + h - header_h - 1.6, table, ha='center', va='center',
            color=color, fontsize=7.2, style='italic', zorder=4)

    # 字段
    line_y = y + h - header_h - 4.0
    for field in fields:
        prefix, rest = field
        if prefix == 'PK':
            txt = f"*  {rest}"
            weight = 'bold'
            fcolor = '#b45309'
        elif prefix == 'FK':
            txt = f"\u2192 {rest}"
            weight = 'normal'
            fcolor = '#1d4ed8'
        else:
            txt = f"   {rest}"
            weight = 'normal'
            fcolor = '#111827'
        ax.text(x + 1.4, line_y, txt, ha='left', va='center',
                fontsize=7.0, color=fcolor, fontweight=weight, zorder=4)
        line_y -= 1.55


def draw_link(ax, points, label_left='', label_right='', color=GREY, mid_label=''):
    """按给定折线点绘制关系连线，并在首尾标注基数"""
    for i in range(len(points) - 1):
        ax.plot([points[i][0], points[i + 1][0]], [points[i][1], points[i + 1][1]],
                color=color, linewidth=1.1, zorder=1, solid_capstyle='round')
    def _offset(pt, nxt, dist=2.8):
        dx = nxt[0] - pt[0]
        dy = nxt[1] - pt[1]
        length = (dx * dx + dy * dy) ** 0.5 or 1
        return pt[0] + dx / length * dist, pt[1] + dy / length * dist

    if label_left:
        px, py = _offset(points[0], points[1])
        ax.text(px, py, label_left, fontsize=7.5, color=NAVY,
                fontweight='bold', ha='center', va='center',
                bbox=dict(boxstyle='circle,pad=0.16', fc='white', ec=NAVY, lw=0.8), zorder=5)
    if label_right:
        px, py = _offset(points[-1], points[-2])
        ax.text(px, py, label_right, fontsize=7.5, color=NAVY,
                fontweight='bold', ha='center', va='center',
                bbox=dict(boxstyle='circle,pad=0.16', fc='white', ec=NAVY, lw=0.8), zorder=5)
    if mid_label:
        mx = sum(pt[0] for pt in points) / len(points)
        my = sum(pt[1] for pt in points) / len(points)
        ax.text(mx + 4.2, my, mid_label, fontsize=7.2, color=NAVY,
                fontweight='bold', ha='center', va='center',
                bbox=dict(boxstyle='round,pad=0.18', fc='white', ec=NAVY, lw=0.8), zorder=5)


def build_er_diagram():
    fig, ax = plt.subplots(figsize=(16, 10.6), dpi=170)
    ax.set_xlim(0, 150)
    ax.set_ylim(0, 100)
    ax.axis('off')

    # ---------- 实体布局（高度按字段数自动计算） ----------
    draw_entity(ax, 4, 68, 26, 'users_user', '用户表', [
        ('PK', 'id'), ('', 'username'), ('', 'password'),
        ('', 'real_name'), ('', 'phone'), ('', 'is_admin'), ('', 'created_at'),
    ])

    draw_entity(ax, 40, 68, 26, 'rooms_roomtype', '房型表', [
        ('PK', 'id'), ('', 'name'), ('', 'price_per_night'),
        ('', 'bed_type'), ('', 'area'), ('', 'max_people'), ('', 'image'),
    ])

    draw_entity(ax, 84, 68, 28, 'rooms_room', '客房表', [
        ('PK', 'id'), ('', 'room_no'), ('FK', 'room_type_id'),
        ('', 'floor'), ('', 'status'), ('', 'remark'), ('', 'created_at'),
    ])

    draw_entity(ax, 84, 44, 28, 'rooms_roomimage', '客房图片表', [
        ('PK', 'id'), ('FK', 'room_id'), ('', 'image'),
        ('', 'is_primary'), ('', 'created_at'),
    ])

    draw_entity(ax, 40, 30, 30, 'bookings_booking', '订单表', [
        ('PK', 'id'), ('', 'booking_no'), ('FK', 'user_id'),
        ('FK', 'room_id'), ('FK', 'room_type_id'),
        ('', 'check_in_date'), ('', 'check_out_date'),
        ('', 'nights'), ('', 'total_amount'),
        ('', 'contact_phone'), ('', 'guests'), ('', 'remark'), ('', 'status'),
    ])

    draw_entity(ax, 84, 4, 28, 'bookings_bookingdetail', '订单明细表', [
        ('PK', 'id'), ('FK', 'booking_id'), ('FK', 'room_id'),
        ('', 'unit_price'), ('', 'nights'), ('', 'subtotal'),
    ])

    draw_entity(ax, 4, 4, 26, 'bookings_checkin', '入住记录表', [
        ('PK', 'id'), ('FK', 'booking_id'), ('FK', 'user_id'),
        ('FK', 'room_id'), ('', 'check_in_time'), ('', 'check_out_time'),
        ('', 'actual_nights'), ('', 'actual_amount'), ('', 'status'),
    ])

    draw_entity(ax, 40, 4, 30, 'payments_payment', '支付记录表', [
        ('PK', 'id'), ('', 'payment_no'), ('FK', 'booking_id'),
        ('FK', 'user_id'), ('', 'amount'), ('', 'method'),
        ('', 'status'), ('', 'paid_at'), ('', 'refunded_at'),
    ])

    draw_entity(ax, 4, 30, 26, 'operations_operationlog', '操作日志表', [
        ('PK', 'id'), ('FK', 'user_id'), ('', 'action'),
        ('', 'target'), ('', 'detail'), ('', 'ip'), ('', 'created_at'),
    ])

    # ---------- 关系连线（1 : N / 1 : 1） ----------
    # 用户 1—N 订单
    draw_link(ax, [(30, 80), (35, 80), (35, 50), (40, 50)], '1', 'N')
    # 用户 1—N 入住记录
    draw_link(ax, [(27, 68), (32, 68), (32, 24), (30, 24)], '1', 'N')
    # 用户 1—N 操作日志（沿最左侧走线，避开其他实体）
    draw_link(ax, [(4, 74), (1.5, 74), (1.5, 39), (4, 39)], '1', 'N')
    # 房型 1—N 客房
    draw_link(ax, [(66, 78), (84, 78)], '1', 'N')
    # 房型 1—N 订单
    draw_link(ax, [(44, 68), (44, 60.2)], '1', 'N')
    # 客房 1—N 客房图片
    draw_link(ax, [(100, 68), (100, 61.8)], '1', 'N')
    # 客房 1—N 订单
    draw_link(ax, [(84, 72), (77, 72), (77, 52), (70, 52)], '1', 'N')
    # 订单 1—N 订单明细
    draw_link(ax, [(70, 34), (77, 34), (77, 12), (84, 12)], '1', 'N')
    # 订单 1—N 支付记录
    draw_link(ax, [(55, 30), (55, 28)])
    ax.text(35.5, 29, '1 : N', fontsize=7.2, color=NAVY, fontweight='bold',
            ha='center', va='center',
            bbox=dict(boxstyle='round,pad=0.18', fc='white', ec=NAVY, lw=0.8), zorder=5)
    # 订单 1—1 入住记录
    draw_link(ax, [(40, 36), (35, 36), (35, 20), (30, 20)], '1', '1')

    # ---------- 图例 ----------
    lx, ly = 118, 40
    ax.add_patch(Rectangle((lx, ly), 29, 26, facecolor='white', edgecolor='#d1d5db', linewidth=1))
    ax.text(lx + 14.5, ly + 23, '图例', ha='center', va='center', fontsize=10, fontweight='bold', color=NAVY)
    ax.text(lx + 2, ly + 18.5, 'PK  主键', fontsize=8, color='#b45309', fontweight='bold')
    ax.text(lx + 2, ly + 14.5, 'FK  外键', fontsize=8, color='#1d4ed8')
    ax.text(lx + 2, ly + 10.5, '1 : N   一对多', fontsize=8, color='#111827')
    ax.text(lx + 2, ly + 6.5, '1 : 1   一对一', fontsize=8, color='#111827')
    ax.text(lx + 2, ly + 2, 'PROTECT：有流水禁止删除', fontsize=6.8, color=GREY)

    # ---------- 标题与注释 ----------
    ax.text(75, 97.5, '酒店客房预订管理系统 E-R 关系图', ha='center', va='center',
            fontsize=17, fontweight='bold', color=NAVY)
    ax.text(75, 1.2, '注：订单对用户/客房/房型、支付对订单、入住对订单均使用 PROTECT 外键，'
                     '禁止删除存在业务流水的数据；图片随客房级联删除，订单明细随订单级联删除。',
            ha='center', va='center', fontsize=8.5, color=GREY)

    out = os.path.join(DOCS_DIR, 'er_diagram.png')
    fig.savefig(out, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'[saved] {out}')


def draw_module_box(ax, x, y, w, h, text, sub=None, fc=LIGHT_BLUE, ec=NAVY, fs=9.5):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=1.2, zorder=2))
    if sub:
        ax.text(x + w / 2, y + h * 0.62, text, ha='center', va='center',
                fontsize=fs, fontweight='bold', color=NAVY, zorder=3)
        ax.text(x + w / 2, y + h * 0.28, sub, ha='center', va='center',
                fontsize=7.6, color=GREY, zorder=3)
    else:
        ax.text(x + w / 2, y + h / 2, text, ha='center', va='center',
                fontsize=fs, color='#111827', zorder=3)


def build_module_diagram():
    fig, ax = plt.subplots(figsize=(13, 10.4), dpi=170)
    ax.set_xlim(0, 120)
    ax.set_ylim(0, 106)
    ax.axis('off')

    # 根节点
    ax.add_patch(Rectangle((38, 88), 44, 8, facecolor=NAVY, edgecolor=NAVY, linewidth=1.5, zorder=2))
    ax.text(60, 92, '酒店客房预订管理系统', ha='center', va='center',
            fontsize=13, fontweight='bold', color='white', zorder=3)

    branches = [
        (6, '用户端', '7 个页面', LIGHT_BLUE, [
            '首页展示（房型/热门客房）',
            '注册 / 登录（JWT）',
            '客房列表（房型/价格/日期筛选）',
            '空闲房查询与客房详情',
            '在线预订（自动计价）',
            '我的订单（支付 / 取消）',
            '个人资料维护',
        ]),
        (43, '管理员端', '7 个页面', LIGHT_GOLD, [
            '管理员登录与权限校验',
            '仪表盘（营业额/入住率/图表）',
            '房型管理（增删改查）',
            '客房管理（含图片与主图）',
            '订单管理与办理入住',
            '退房结算与支付记录',
            '用户管理与操作日志',
        ]),
        (80, '后端服务', '5 个应用 / 28 条路由', '#e8f1ec', [
            'users 用户与认证',
            'rooms 房型与客房',
            'bookings 预订/入住/统计',
            'payments 支付与退款',
            'operations 操作日志',
            'MySQL 数据库（9 张表）',
            'JWT 认证与权限隔离',
        ]),
    ]

    for x, title, sub, color, children in branches:
        # 分支标题
        ax.add_patch(Rectangle((x, 72), 34, 8, facecolor=color, edgecolor=NAVY, linewidth=1.4, zorder=2))
        ax.text(x + 17, 77.6, title, ha='center', va='center', fontsize=11.5, fontweight='bold', color=NAVY, zorder=3)
        ax.text(x + 17, 74.2, sub, ha='center', va='center', fontsize=8, color=GREY, zorder=3)

        # 根 → 分支
        ax.plot([x + 17, x + 17], [88, 80], color=NAVY, linewidth=1.2, zorder=1)

        # 子模块（自上而下），竖干止于最后一个子模块
        trunk_x = x + 2
        first_y = 64
        last_y = first_y - (len(children) - 1) * 8
        ax.plot([x + 17, trunk_x], [72, 72], color=GREY, linewidth=1.1, zorder=1)
        ax.plot([trunk_x, trunk_x], [72, last_y + 3], color=GREY, linewidth=1.1, zorder=1)

        y = first_y
        for child in children:
            ax.add_patch(Rectangle((x + 6, y), 28, 6, facecolor='white', edgecolor='#9ca3af', linewidth=1, zorder=2))
            ax.text(x + 20, y + 3, child, ha='center', va='center', fontsize=8.2, color='#111827', zorder=3)
            ax.plot([trunk_x, x + 6], [y + 3, y + 3], color=GREY, linewidth=1, zorder=1)
            y -= 8

    # 说明
    ax.text(60, 4, '说明：前端 14 个页面通过统一 API 封装调用后端 28 条 REST 路由；'
                   '后端按业务域拆分为 5 个 Django 应用，共享 MySQL 数据库。',
            ha='center', va='center', fontsize=8.5, color=GREY)

    ax.text(60, 102, '酒店客房预订管理系统 功能模块图', ha='center', va='center',
            fontsize=17, fontweight='bold', color=NAVY)

    out = os.path.join(DOCS_DIR, 'module_diagram.png')
    fig.savefig(out, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'[saved] {out}')


if __name__ == '__main__':
    os.makedirs(DOCS_DIR, exist_ok=True)
    build_er_diagram()
    build_module_diagram()
    sys.exit(0)
