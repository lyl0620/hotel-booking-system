"""
酒店客房预订管理系统 - REST API 接口验证脚本
覆盖：注册/登录/客房列表/空闲客房/创建预订/模拟支付/我的订单/取消退款/
      管理员登录/房型CRUD/入住登记/退房/统计仪表盘/操作日志
用法：python scripts/verify_api.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hotel_manage.settings')

import django
django.setup()

from rest_framework.test import APIClient

PASS = 0
FAIL = 0
RESULTS = []


def check(name, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name} {extra}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} {extra}")
    RESULTS.append((name, cond))


def summary():
    print(f"\n===== 验证结果: 通过 {PASS} / 失败 {FAIL} =====")
    return PASS, FAIL


def main():
    from bookings.models import Booking, CheckIn
    from payments.models import Payment
    from rooms.models import Room, RoomType, RoomImage
    from django.utils import timezone
    from datetime import timedelta
    _td = timezone.localdate()
    d1 = _td.isoformat()                    # 今天
    d2 = (_td + timedelta(days=1)).isoformat()      # 明天
    d3 = (_td + timedelta(days=2)).isoformat()
    d4 = (_td + timedelta(days=3)).isoformat()
    d5 = (_td + timedelta(days=5)).isoformat()

    print("========== 1. 注册 ==========")
    c = APIClient()
    r = c.post('/api/auth/register', {'username': 'reg_test', 'password': 'reg123456', 'real_name': '注册测试', 'phone': '13700000000'}, format='json')
    check('注册新用户返回 201', r.status_code == 201, f"(HTTP {r.status_code})")
    check('注册返回用户名', r.data.get('user', {}).get('username') == 'reg_test')
    r2 = c.post('/api/auth/register', {'username': 'reg_test', 'password': 'reg123456', 'real_name': '重复', 'phone': '13700000001'}, format='json')
    check('重复用户名被拒绝 400', r2.status_code == 400, f"(HTTP {r2.status_code})")

    print("========== 2. 登录 ==========")
    r = c.post('/api/auth/login', {'username': 'test01', 'password': 'test123456'}, format='json')
    check('普通用户登录返回 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('登录返回 access token', bool(r.data.get('access')))
    check('登录返回 refresh token', bool(r.data.get('refresh')))
    user_token = r.data['access']

    r = c.post('/api/auth/login', {'username': 'test01', 'password': 'wrong'}, format='json')
    check('错误密码登录拒绝 401', r.status_code == 401, f"(HTTP {r.status_code})")

    print("========== 3. 权限隔离 ==========")
    anon = APIClient()
    r = anon.get('/api/rooms/list')
    check('未登录访问客房列表 401/403 拒绝', r.status_code in (401, 403), f"(HTTP {r.status_code})")
    r = anon.post('/api/bookings/create', {}, format='json')
    check('未登录创建预订 401/403 拒绝', r.status_code in (401, 403), f"(HTTP {r.status_code})")

    cu = APIClient()
    cu.credentials(HTTP_AUTHORIZATION=f'Bearer {user_token}')
    r = cu.get('/api/admin/rooms')
    check('普通用户访问管理接口 403', r.status_code == 403, f"(HTTP {r.status_code})")

    print("========== 4. 客房列表 / 空闲查询 / 详情 ==========")
    r = cu.get('/api/rooms/list')
    check('客房列表返回 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('客房列表 14 间', len(r.data) == 14, f"(数量 {len(r.data)})")
    r = cu.get('/api/rooms/list?room_type=标准间')
    check('按房型筛选', r.status_code == 200 and all(x['room_type_name'] == '标准间' for x in r.data), f"(数量 {len(r.data)})")
    r = cu.get('/api/rooms/list?min_price=200&max_price=400')
    check('按价格区间筛选', r.status_code == 200 and all(200 <= float(x['room_type_price']) <= 400 for x in r.data), f"(数量 {len(r.data)})")

    r = cu.get(f'/api/rooms/available?check_in_date={d1}&check_out_date={d2}')
    check('空闲客房查询 200', r.status_code == 200, f"(HTTP {r.status_code})")
    available_ids = [x['id'] for x in r.data]
    check('空闲客房排除维修/停用(12间)', len(available_ids) == 12, f"(数量 {len(available_ids)})")

    room_101 = Room.objects.get(room_no='101')
    r = cu.get(f'/api/rooms/{room_101.id}')
    check('客房详情返回 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('客房详情含房型与图片字段', r.data.get('room_no') == '101' and 'images' in r.data)

    print("========== 5. 创建预订 ==========")
    r = cu.post('/api/bookings/create', {'room_id': room_101.id, 'check_in_date': d1, 'check_out_date': d2}, format='json')
    check('创建预订返回 201', r.status_code == 201, f"(HTTP {r.status_code})")
    booking1 = r.data
    check('订单号 BK 前缀', booking1['booking_no'].startswith('BK'))
    check('自动计算晚数=1', booking1['nights'] == 1)
    check('自动计算金额=158(单人间158×1)', float(booking1['total_amount']) == 158.0, f"(金额 {booking1['total_amount']})")
    check('状态=待支付', booking1['status'] == 'pending')
    check('包含订单明细', len(booking1['details']) == 1 and float(booking1['details'][0]['subtotal']) == 158.0)

    # 冲突检查：同房间同日期再次预订
    r = cu.post('/api/bookings/create', {'room_id': room_101.id, 'check_in_date': d1, 'check_out_date': d2}, format='json')
    check('日期冲突被拒绝 400', r.status_code == 400, f"(HTTP {r.status_code})")
    # 冲突检查：重叠区间（d1~d3 与 d1~d2 重叠）
    r = cu.post('/api/bookings/create', {'room_id': room_101.id, 'check_in_date': d1, 'check_out_date': d3}, format='json')
    check('重叠区间被拒绝 400', r.status_code == 400, f"(HTTP {r.status_code})")
    # 不冲突日期可订
    r = cu.post('/api/bookings/create', {'room_id': room_101.id, 'check_in_date': d4, 'check_out_date': d5}, format='json')
    check('不冲突日期可预订 201', r.status_code == 201, f"(HTTP {r.status_code})")
    booking_cancel = r.data
    check('第二单金额=316(2晚×158)', float(booking_cancel['total_amount']) == 316.0)
    # 维修房间不可订
    room_103 = Room.objects.get(room_no='103')
    r = cu.post('/api/bookings/create', {'room_id': room_103.id, 'check_in_date': d1, 'check_out_date': d2}, format='json')
    check('维修房间不可预订 400', r.status_code == 400, f"(HTTP {r.status_code})")

    print("========== 6. 模拟支付 ==========")
    r = cu.post('/api/payments/pay', {'booking_id': booking1['id'], 'method': '模拟支付'}, format='json')
    check('支付返回 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('支付记录状态=成功', r.data['payment']['status'] == 'success')
    b1_db = Booking.objects.get(pk=booking1['id'])
    check('数据库订单状态=已支付', b1_db.status == 'paid')
    check('支付记录已落库且金额一致', Payment.objects.filter(booking=b1_db, status='success', amount=158.0).exists())

    print("========== 7. 我的订单 ==========")
    r = cu.get('/api/my/bookings')
    check('我的订单列表 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('列表包含本人订单(≥2)', any(x['id'] == booking1['id'] for x in r.data), f"(数量 {len(r.data)})")
    r = cu.get(f'/api/my/bookings/{booking1["id"]}')
    check('订单详情含明细', r.status_code == 200 and len(r.data['details']) == 1, f"(HTTP {r.status_code})")
    # 权限：test02 看不到 test01 的订单
    c2 = APIClient()
    r2 = c2.post('/api/auth/login', {'username': 'test02', 'password': 'test123456'}, format='json')
    cu2 = APIClient()
    cu2.credentials(HTTP_AUTHORIZATION=f'Bearer {r2.data["access"]}')
    r = cu2.get(f'/api/my/bookings/{booking1["id"]}')
    check('他人订单不可见 404', r.status_code == 404, f"(HTTP {r.status_code})")

    print("========== 8. 取消订单（含退款） ==========")
    # 先支付第二单再取消
    r = cu.post('/api/payments/pay', {'booking_id': booking_cancel['id']}, format='json')
    check('第二单支付成功', r.status_code == 200)
    r = cu.post(f'/api/my/bookings/{booking_cancel["id"]}/cancel', {}, format='json')
    check('已支付订单取消返回 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('取消提示自动退款', '退款' in r.data['message'])
    bc_db = Booking.objects.get(pk=booking_cancel['id'])
    check('数据库订单状态=已取消', bc_db.status == 'cancelled')
    check('数据库支付记录=已退款', Payment.objects.filter(booking=bc_db, status='refunded').exists())
    # 已取消订单不可再取消
    r = cu.post(f'/api/my/bookings/{booking_cancel["id"]}/cancel', {}, format='json')
    check('重复取消被拒绝 400', r.status_code == 400, f"(HTTP {r.status_code})")

    print("========== 9. 个人资料 ==========")
    r = cu.get('/api/my/profile')
    check('查看个人资料 200', r.status_code == 200 and r.data['username'] == 'test01', f"(HTTP {r.status_code})")
    r = cu.put('/api/my/profile', {'real_name': '测试用户一改', 'phone': '13911112222'}, format='json')
    check('修改个人资料 200', r.status_code == 200 and r.data['real_name'] == '测试用户一改', f"(HTTP {r.status_code})")
    cu.put('/api/my/profile', {'real_name': '测试用户一'}, format='json')

    print("========== 10. 管理员登录与权限 ==========")
    ca = APIClient()
    r = ca.post('/api/auth/login', {'username': 'admin', 'password': 'admin123'}, format='json')
    check('管理员登录 200', r.status_code == 200, f"(HTTP {r.status_code})")
    admin_token = r.data['access']
    check('管理员 is_admin=True', r.data['user']['is_admin'] is True)
    ca.credentials(HTTP_AUTHORIZATION=f'Bearer {admin_token}')
    r = ca.get('/api/admin/rooms')
    check('管理员访问管理接口 200', r.status_code == 200, f"(HTTP {r.status_code})")

    print("========== 11. 房型 CRUD ==========")
    r = ca.post('/api/admin/room-types', {'name': '家庭套房', 'description': '家庭出游首选', 'price_per_night': 688, 'bed_type': '大床+单人床', 'area': '58㎡', 'max_people': 4}, format='json')
    check('新建房型 201', r.status_code == 201, f"(HTTP {r.status_code})")
    new_rt_id = r.data['id']
    r = ca.put(f'/api/admin/room-types/{new_rt_id}', {'price_per_night': 788}, format='json')
    check('修改房型价格 200', r.status_code == 200 and float(r.data['price_per_night']) == 788, f"(HTTP {r.status_code})")
    r = ca.delete(f'/api/admin/room-types/{new_rt_id}')
    check('删除房型 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('房型已删除', not RoomType.objects.filter(pk=new_rt_id).exists())
    # 有客房的房型不可删
    rt_std = RoomType.objects.get(name='标准间')
    r = ca.delete(f'/api/admin/room-types/{rt_std.id}')
    check('有客房房型删除被拒 400', r.status_code == 400, f"(HTTP {r.status_code})")

    print("========== 12. 客房 CRUD ==========")
    r = ca.post('/api/admin/rooms', {'room_no': '105', 'room_type': rt_std.id, 'floor': 1, 'status': 'available'}, format='json')
    check('新建客房 201', r.status_code == 201, f"(HTTP {r.status_code})")
    new_room_id = r.data['id']
    r = ca.put(f'/api/admin/rooms/{new_room_id}', {'status': 'maintenance', 'remark': '测试维修'}, format='json')
    check('修改客房状态 200', r.status_code == 200 and r.data['status'] == 'maintenance', f"(HTTP {r.status_code})")
    r = ca.delete(f'/api/admin/rooms/{new_room_id}')
    check('删除客房 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('客房已删除', not Room.objects.filter(pk=new_room_id).exists())

    print("========== 12.5 客房图片管理 ==========")
    import base64
    from django.core.files.uploadedfile import SimpleUploadedFile
    png_bytes = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')
    r = ca.post(f'/api/admin/rooms/{room_101.id}/images', {'image': SimpleUploadedFile('room101_test.png', png_bytes, content_type='image/png'), 'is_primary': 'true'}, format='multipart')
    check('上传客房图片 201', r.status_code == 201, f"(HTTP {r.status_code})")
    img_id = r.data['id']
    check('图片归属客房', r.data['room'] == room_101.id)
    r = ca.delete(f'/api/admin/images/{img_id}')
    check('删除客房图片 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('图片已删除', not RoomImage.objects.filter(pk=img_id).exists())

    print("========== 13. 入住登记与退房 ==========")
    r = ca.post('/api/admin/check-ins', {'booking_id': booking1['id']}, format='json')
    check('入住登记 201', r.status_code == 201, f"(HTTP {r.status_code})")
    checkin_id = r.data['id']
    check('入住记录状态=已入住', r.data['status'] == 'checked_in')
    b1_db = Booking.objects.get(pk=booking1['id'])
    check('数据库订单状态=已入住', b1_db.status == 'checked_in')
    # 重复入住被拒
    r = ca.post('/api/admin/check-ins', {'booking_id': booking1['id']}, format='json')
    check('重复入住被拒 400', r.status_code == 400, f"(HTTP {r.status_code})")

    r = ca.post(f'/api/admin/check-ins/{checkin_id}/checkout', {}, format='json')
    check('退房返回 200', r.status_code == 200, f"(HTTP {r.status_code})")
    check('退房计算实际金额', float(r.data['check_in']['actual_amount']) > 0 and r.data['check_in']['status'] == 'checked_out')
    b1_db = Booking.objects.get(pk=booking1['id'])
    check('数据库订单状态=已完成', b1_db.status == 'completed')

    print("========== 14. 订单管理 / 支付记录 / 用户管理 ==========")
    r = ca.get('/api/admin/bookings')
    check('管理员订单列表 200', r.status_code == 200, f"(HTTP {r.status_code})")
    r = ca.get('/api/admin/bookings?status=cancelled')
    check('按状态筛选订单', r.status_code == 200 and all(x['status'] == 'cancelled' for x in r.data), f"(HTTP {r.status_code})")
    r = ca.get(f'/api/admin/bookings/{booking1["id"]}')
    check('管理员订单详情 200', r.status_code == 200 and len(r.data['details']) == 1, f"(HTTP {r.status_code})")
    r = ca.get('/api/admin/payments')
    check('支付记录列表 200', r.status_code == 200 and len(r.data) >= 2, f"(HTTP {r.status_code})")
    from users.models import User
    r = ca.get('/api/admin/users')
    check('用户管理列表 200', r.status_code == 200 and any(u['username'] == 'test01' for u in r.data), f"(HTTP {r.status_code})")
    u = User.objects.get(username='test01')
    r = ca.put(f'/api/admin/users/{u.id}', {'phone': '13900000009'}, format='json')
    check('修改用户资料 200', r.status_code == 200 and r.data['phone'] == '13900000009', f"(HTTP {r.status_code})")
    User.objects.filter(pk=u.id).update(phone='13900000001')

    print("========== 15. 统计仪表盘 ==========")
    r = ca.get('/api/admin/dashboard/stats')
    check('统计仪表盘 200', r.status_code == 200, f"(HTTP {r.status_code})")
    s = r.data
    check('营业额>0(已完成订单)', float(s['total_revenue']) >= 158.0, f"(营业额 {s['total_revenue']})")
    check('订单量≥2', s['total_orders'] >= 2, f"(订单量 {s['total_orders']})")
    check('房型统计含标准间', any(x['name'] == '标准间' for x in s['room_type_stats']), f"(房型统计 {len(s['room_type_stats'])})")
    check('入住率字段存在', 'occupancy_rate' in s)

    print("========== 16. 操作日志 ==========")
    r = ca.get('/api/admin/logs')
    check('操作日志列表 200', r.status_code == 200, f"(HTTP {r.status_code})")
    actions = [x['action'] for x in r.data]
    check('管理操作已记录日志', any(a in actions for a in ('check_in', 'checkout', 'create')), f"(日志条数 {len(r.data)})")

    print("========== 17. 数据库最终状态 ==========")
    check('订单总数=2', Booking.objects.count() == 2, f"(订单 {Booking.objects.count()})")
    check('入住记录 1 条', CheckIn.objects.count() == 1)
    check('支付记录 2 条(成功1+退款1)', Payment.objects.count() == 2, f"(支付 {Payment.objects.count()})")

    summary()


if __name__ == '__main__':
    main()
