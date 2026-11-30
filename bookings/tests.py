"""
bookings 应用单元测试
覆盖：创建预订（计价/冲突/校验）、我的订单、取消退款、入住登记、退房结算、统计仪表盘、权限隔离
运行：python manage.py test bookings
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking, BookingDetail, CheckIn
from operations.models import OperationLog
from payments.models import Payment
from rooms.models import Room, RoomType

User = get_user_model()


class BaseBookingTestCase(TestCase):
    """公共测试数据：管理员、两个用户、房型与客房"""

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username='admin_test', password='admin123456', is_admin=True)
        self.user = User.objects.create_user(username='user_test', password='user123456')
        self.other = User.objects.create_user(username='other_test', password='user123456')

        self.single = RoomType.objects.create(name='单人间', price_per_night=Decimal('158.00'))
        self.standard = RoomType.objects.create(name='标准间', price_per_night=Decimal('268.00'))
        self.room101 = Room.objects.create(room_no='101', room_type=self.single, floor=1)
        self.room201 = Room.objects.create(room_no='201', room_type=self.standard, floor=2)
        self.room_broken = Room.objects.create(room_no='999', room_type=self.single, floor=9, status='maintenance')

        self.today = timezone.localdate()

    def auth(self, user=None):
        self.client.force_authenticate(user=user or self.user)
        return self.client

    def d(self, offset):
        """相对今天的日期字符串"""
        return (self.today + timedelta(days=offset)).isoformat()

    def create_booking_api(self, room=None, start=1, nights=2, user=None):
        self.auth(user or self.user)
        return self.client.post('/api/bookings/create/', {
            'room_id': (room or self.room101).pk,
            'check_in_date': self.d(start),
            'check_out_date': self.d(start + nights),
        }, format='json')

    def make_booking(self, room=None, status='paid', start=1, nights=2, user=None):
        room = room or self.room101
        d_in = self.today + timedelta(days=start)
        return Booking.objects.create(
            booking_no=f'BK{room.room_no}-{start}-{nights}-{status}',
            user=user or self.user, room=room, room_type=room.room_type,
            check_in_date=d_in, check_out_date=d_in + timedelta(days=nights),
            nights=nights, total_amount=room.room_type.price_per_night * nights, status=status,
        )


class CreateBookingAPITestCase(BaseBookingTestCase):
    """创建预订 /api/bookings/create/"""

    url = '/api/bookings/create/'

    def test_create_success_with_auto_pricing(self):
        """创建成功：自动算晚数/金额，生成订单号与明细，状态待支付"""
        resp = self.create_booking_api(room=self.room201, start=1, nights=3)
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['nights'], 3)
        self.assertEqual(Decimal(resp.data['total_amount']), Decimal('804.00'))  # 268 × 3
        self.assertEqual(resp.data['status'], 'pending')
        self.assertTrue(resp.data['booking_no'].startswith('BK'))
        self.assertEqual(len(resp.data['details']), 1)
        self.assertEqual(Decimal(resp.data['details'][0]['unit_price']), Decimal('268.00'))

        booking = Booking.objects.get(pk=resp.data['id'])
        self.assertEqual(booking.user, self.user)
        self.assertEqual(BookingDetail.objects.filter(booking=booking).count(), 1)

    def test_create_requires_login(self):
        """未登录：401"""
        resp = self.client.post(self.url, {
            'room_id': self.room101.pk, 'check_in_date': self.d(1), 'check_out_date': self.d(3),
        }, format='json')
        self.assertEqual(resp.status_code, 401)

    def test_create_missing_params(self):
        """缺少参数：400"""
        self.auth()
        resp = self.client.post(self.url, {'room_id': self.room101.pk}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_create_invalid_date_format(self):
        """日期格式错误：400"""
        self.auth()
        resp = self.client.post(self.url, {
            'room_id': self.room101.pk, 'check_in_date': '2026/01/01', 'check_out_date': '2026-01-03',
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_create_checkout_not_after_checkin(self):
        """退房日期不晚于入住日期：400"""
        self.auth()
        resp = self.client.post(self.url, {
            'room_id': self.room101.pk, 'check_in_date': self.d(3), 'check_out_date': self.d(3),
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_create_past_date_rejected(self):
        """入住日期早于今天：400"""
        self.auth()
        resp = self.client.post(self.url, {
            'room_id': self.room101.pk, 'check_in_date': self.d(-2), 'check_out_date': self.d(1),
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_create_room_under_maintenance(self):
        """维修中的客房不可预订：400"""
        resp = self.create_booking_api(room=self.room_broken)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('不可预订', resp.data['detail'])

    def test_create_room_not_found(self):
        """客房不存在：404"""
        self.auth()
        resp = self.client.post(self.url, {
            'room_id': 999999, 'check_in_date': self.d(1), 'check_out_date': self.d(3),
        }, format='json')
        self.assertEqual(resp.status_code, 404)

    def test_create_conflict_overlapping_dates(self):
        """日期重叠的重复预订被拒绝：400"""
        first = self.create_booking_api(start=1, nights=2)      # [d1, d3)
        self.assertEqual(first.status_code, 201)
        second = self.create_booking_api(start=2, nights=2)     # [d2, d4) 与上单重叠
        self.assertEqual(second.status_code, 400)
        self.assertIn('已被预订', second.data['detail'])

    def test_create_adjacent_dates_allowed(self):
        """首尾相接的预订允许：退房当天可再次入住"""
        first = self.create_booking_api(start=1, nights=2)      # [d1, d3)
        self.assertEqual(first.status_code, 201)
        second = self.create_booking_api(start=3, nights=2)     # [d3, d5)
        self.assertEqual(second.status_code, 201)

    def test_cancelled_booking_frees_dates(self):
        """取消订单后同日期可重新预订"""
        first = self.create_booking_api(start=1, nights=2)
        self.assertEqual(first.status_code, 201)
        cancel = self.client.post(f"/api/my/bookings/{first.data['id']}/cancel/")
        self.assertEqual(cancel.status_code, 200)
        again = self.create_booking_api(start=1, nights=2)
        self.assertEqual(again.status_code, 201)

    def test_different_rooms_same_dates_allowed(self):
        """同日期不同客房可并行预订"""
        self.assertEqual(self.create_booking_api(room=self.room101, start=1).status_code, 201)
        self.assertEqual(self.create_booking_api(room=self.room201, start=1).status_code, 201)


class MyBookingsAPITestCase(BaseBookingTestCase):
    """我的订单 /api/my/bookings/"""

    def test_only_own_bookings(self):
        """只能看到自己的订单"""
        mine = self.make_booking(room=self.room101, user=self.user)
        self.make_booking(room=self.room201, user=self.other, start=5)
        self.auth()
        resp = self.client.get('/api/my/bookings/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([b['id'] for b in resp.data], [mine.id])

    def test_filter_by_status(self):
        """按状态筛选"""
        self.make_booking(status='pending', start=1)
        self.make_booking(status='paid', room=self.room201, start=5)
        self.auth()
        resp = self.client.get('/api/my/bookings/', {'status': 'paid'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['status'], 'paid')

    def test_anonymous_denied(self):
        """未登录：401"""
        self.assertEqual(self.client.get('/api/my/bookings/').status_code, 401)

    def test_detail_of_others_booking_denied(self):
        """查看他人订单详情：404"""
        booking = self.make_booking(user=self.other)
        self.auth()
        resp = self.client.get(f'/api/my/bookings/{booking.pk}/')
        self.assertEqual(resp.status_code, 404)

    def test_detail_contains_details(self):
        """我的订单详情包含明细"""
        booking = self.make_booking()
        BookingDetail.objects.create(booking=booking, room=booking.room, room_type=booking.room_type,
                                     unit_price=booking.room_type.price_per_night, nights=booking.nights,
                                     subtotal=booking.total_amount)
        self.auth()
        resp = self.client.get(f'/api/my/bookings/{booking.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['details']), 1)
        self.assertEqual(resp.data['room_no'], '101')


class CancelBookingAPITestCase(BaseBookingTestCase):
    """取消订单 /api/my/bookings/<pk>/cancel/"""

    def test_cancel_pending(self):
        """待支付订单：直接取消，不产生退款"""
        booking = self.make_booking(status='pending')
        self.auth()
        resp = self.client.post(f'/api/my/bookings/{booking.pk}/cancel/')
        self.assertEqual(resp.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, 'cancelled')

    def test_cancel_paid_triggers_refund(self):
        """已支付订单：取消后支付记录置为已退款并记录日志"""
        booking = self.make_booking(status='paid')
        payment = Payment.objects.create(
            payment_no='PAY-TEST-1', booking=booking, user=self.user,
            amount=booking.total_amount, status='success', paid_at=timezone.now(),
        )
        self.auth()
        resp = self.client.post(f'/api/my/bookings/{booking.pk}/cancel/')
        self.assertEqual(resp.status_code, 200)
        booking.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(booking.status, 'cancelled')
        self.assertEqual(payment.status, 'refunded')
        self.assertIsNotNone(payment.refunded_at)
        self.assertTrue(OperationLog.objects.filter(action='refund').exists())

    def test_cancel_checked_in_rejected(self):
        """已入住订单不可取消：400"""
        booking = self.make_booking(status='checked_in')
        self.auth()
        resp = self.client.post(f'/api/my/bookings/{booking.pk}/cancel/')
        self.assertEqual(resp.status_code, 400)

    def test_cancel_completed_rejected(self):
        """已完成订单不可取消：400"""
        booking = self.make_booking(status='completed')
        self.auth()
        resp = self.client.post(f'/api/my/bookings/{booking.pk}/cancel/')
        self.assertEqual(resp.status_code, 400)

    def test_cancel_others_booking_denied(self):
        """不能取消他人订单：404"""
        booking = self.make_booking(user=self.other)
        self.auth()
        resp = self.client.post(f'/api/my/bookings/{booking.pk}/cancel/')
        self.assertEqual(resp.status_code, 404)

    def test_cancel_nonexistent_booking(self):
        """订单不存在：404"""
        self.auth()
        self.assertEqual(self.client.post('/api/my/bookings/999999/cancel/').status_code, 404)


class AdminCheckInAPITestCase(BaseBookingTestCase):
    """入住登记 /api/admin/check-ins/"""

    url = '/api/admin/check-ins/'

    def test_normal_user_denied(self):
        """普通用户无权办理入住：403"""
        self.auth()
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_check_in_success(self):
        """已支付订单办理入住：订单转已入住，生成入住记录，写操作日志"""
        booking = self.make_booking(status='paid')
        self.auth(self.admin)
        resp = self.client.post(self.url, {'booking_id': booking.pk}, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['status'], 'checked_in')
        self.assertEqual(resp.data['operator_name'], 'admin_test')

        booking.refresh_from_db()
        self.assertEqual(booking.status, 'checked_in')
        self.assertEqual(CheckIn.objects.filter(booking=booking).count(), 1)
        self.assertTrue(OperationLog.objects.filter(action='check_in').exists())

    def test_check_in_requires_paid_status(self):
        """未支付订单不能入住：400"""
        booking = self.make_booking(status='pending')
        self.auth(self.admin)
        resp = self.client.post(self.url, {'booking_id': booking.pk}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_check_in_twice_rejected(self):
        """重复办理入住：400"""
        booking = self.make_booking(status='paid')
        self.auth(self.admin)
        self.assertEqual(self.client.post(self.url, {'booking_id': booking.pk}, format='json').status_code, 201)
        resp = self.client.post(self.url, {'booking_id': booking.pk}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_check_in_missing_booking_id(self):
        """缺少 booking_id：400"""
        self.auth(self.admin)
        resp = self.client.post(self.url, {}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_check_in_booking_not_found(self):
        """订单不存在：404"""
        self.auth(self.admin)
        resp = self.client.post(self.url, {'booking_id': 999999}, format='json')
        self.assertEqual(resp.status_code, 404)

    def test_list_check_ins(self):
        """管理员查看入住记录列表"""
        booking = self.make_booking(status='paid')
        CheckIn.objects.create(booking=booking, user=self.user, room=booking.room,
                               check_in_time=timezone.now(), actual_nights=booking.nights,
                               actual_amount=booking.total_amount, operator=self.admin, status='checked_in')
        self.auth(self.admin)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['booking_no'], booking.booking_no)


class AdminCheckoutAPITestCase(BaseBookingTestCase):
    """退房结算 /api/admin/check-ins/<pk>/checkout/"""

    def make_checked_in(self, days_ago=0, nights=2):
        booking = self.make_booking(status='checked_in')
        checkin = CheckIn.objects.create(
            booking=booking, user=self.user, room=booking.room,
            check_in_time=timezone.now() - timedelta(days=days_ago),
            actual_nights=nights, actual_amount=booking.total_amount,
            operator=self.admin, status='checked_in',
        )
        return booking, checkin

    def test_checkout_success(self):
        """退房：按实际晚数重算金额，订单转已完成"""
        booking, checkin = self.make_checked_in(days_ago=2, nights=2)
        self.auth(self.admin)
        resp = self.client.post(f'/api/admin/check-ins/{checkin.pk}/checkout/')
        self.assertEqual(resp.status_code, 200)

        checkin.refresh_from_db()
        booking.refresh_from_db()
        self.assertEqual(checkin.status, 'checked_out')
        self.assertEqual(checkin.actual_nights, 2)
        self.assertEqual(checkin.actual_amount, Decimal('316.00'))   # 158 × 2
        self.assertEqual(booking.status, 'completed')
        self.assertEqual(booking.nights, 2)
        self.assertIsNotNone(checkin.check_out_time)
        self.assertTrue(OperationLog.objects.filter(action='checkout').exists())

    def test_checkout_same_day_charges_one_night(self):
        """当天入住当天退房按 1 晚计费"""
        booking, checkin = self.make_checked_in(days_ago=0, nights=2)
        self.auth(self.admin)
        resp = self.client.post(f'/api/admin/check-ins/{checkin.pk}/checkout/')
        self.assertEqual(resp.status_code, 200)
        checkin.refresh_from_db()
        self.assertEqual(checkin.actual_nights, 1)
        self.assertEqual(checkin.actual_amount, Decimal('158.00'))

    def test_checkout_twice_rejected(self):
        """重复退房：400"""
        booking, checkin = self.make_checked_in(days_ago=1)
        self.auth(self.admin)
        self.assertEqual(self.client.post(f'/api/admin/check-ins/{checkin.pk}/checkout/').status_code, 200)
        resp = self.client.post(f'/api/admin/check-ins/{checkin.pk}/checkout/')
        self.assertEqual(resp.status_code, 400)

    def test_checkout_unchecked_booking_rejected(self):
        """未入住的订单不能退房：400"""
        booking = self.make_booking(status='paid')
        checkin = CheckIn.objects.create(booking=booking, user=self.user, room=booking.room,
                                         status='checked_in')
        booking.status = 'paid'
        booking.save(update_fields=['status'])
        self.auth(self.admin)
        resp = self.client.post(f'/api/admin/check-ins/{checkin.pk}/checkout/')
        self.assertEqual(resp.status_code, 400)

    def test_checkout_not_found(self):
        """入住记录不存在：404"""
        self.auth(self.admin)
        self.assertEqual(self.client.post('/api/admin/check-ins/999999/checkout/').status_code, 404)

    def test_normal_user_denied(self):
        """普通用户无权退房：403"""
        booking, checkin = self.make_checked_in()
        self.auth()
        self.assertEqual(self.client.post(f'/api/admin/check-ins/{checkin.pk}/checkout/').status_code, 403)


class DashboardStatsAPITestCase(BaseBookingTestCase):
    """统计仪表盘 /api/admin/dashboard/stats/"""

    url = '/api/admin/dashboard/stats/'

    def test_normal_user_denied(self):
        """普通用户无权查看统计：403"""
        self.auth()
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_stats_structure_and_revenue(self):
        """营业额只统计已支付/已入住/已完成订单"""
        self.make_booking(room=self.room101, status='paid', start=1)          # 316
        self.make_booking(room=self.room201, status='completed', start=5)     # 536
        self.make_booking(room=self.room101, status='pending', start=9)       # 不计入
        self.make_booking(room=self.room201, status='cancelled', start=13)    # 不计入

        self.auth(self.admin)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Decimal(str(resp.data['total_revenue'])), Decimal('852.00'))
        self.assertEqual(resp.data['total_orders'], 4)
        self.assertEqual(resp.data['status_counts']['paid'], 1)
        self.assertEqual(resp.data['status_counts']['completed'], 1)
        self.assertEqual(resp.data['rooms_total'], 3)
        self.assertEqual(len(resp.data['room_type_stats']), 2)
        self.assertEqual(len(resp.data['recent_orders']), 4)

    def test_occupancy_rate(self):
        """入住率 = 已入住房间数 / 客房总数"""
        booking = self.make_booking(status='checked_in')
        CheckIn.objects.create(booking=booking, user=self.user, room=booking.room,
                               check_in_time=timezone.now(), operator=self.admin, status='checked_in')
        self.auth(self.admin)
        resp = self.client.get(self.url)
        self.assertEqual(resp.data['occupied_rooms'], 1)
        self.assertEqual(resp.data['rooms_total'], 3)
        self.assertAlmostEqual(resp.data['occupancy_rate'], 33.33, places=2)

    def test_room_type_stats_detail(self):
        """房型统计包含房间数/订单数/营收"""
        self.make_booking(room=self.room201, status='paid', start=1)
        self.auth(self.admin)
        resp = self.client.get(self.url)
        standard = next(i for i in resp.data['room_type_stats'] if i['name'] == '标准间')
        self.assertEqual(standard['room_count'], 1)
        self.assertEqual(standard['order_count'], 1)
        self.assertEqual(Decimal(str(standard['revenue'])), Decimal('536.00'))


class AdminBookingAPITestCase(BaseBookingTestCase):
    """管理员订单管理 /api/admin/bookings/"""

    def test_list_all_bookings(self):
        """管理员可查看全部用户订单"""
        self.make_booking(user=self.user, start=1)
        self.make_booking(user=self.other, room=self.room201, start=5)
        self.auth(self.admin)
        resp = self.client.get('/api/admin/bookings/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

    def test_filter_by_status(self):
        """按状态筛选订单"""
        self.make_booking(status='paid', start=1)
        self.make_booking(status='pending', room=self.room201, start=5)
        self.auth(self.admin)
        resp = self.client.get('/api/admin/bookings/', {'status': 'pending'})
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['status'], 'pending')

    def test_detail(self):
        """订单详情"""
        booking = self.make_booking()
        self.auth(self.admin)
        resp = self.client.get(f'/api/admin/bookings/{booking.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['booking_no'], booking.booking_no)

    def test_normal_user_denied(self):
        """普通用户无权访问管理员订单列表：403"""
        self.auth()
        self.assertEqual(self.client.get('/api/admin/bookings/').status_code, 403)
