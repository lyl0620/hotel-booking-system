"""
payments 应用单元测试
覆盖：模拟支付、重复支付、越权支付、支付记录管理列表、状态筛选与权限隔离
运行：python manage.py test payments
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking
from payments.models import Payment
from rooms.models import Room, RoomType

User = get_user_model()


class BasePaymentTestCase(TestCase):
    """公共测试数据：管理员、两名用户、1 个房型 2 间客房"""

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username='admin_test', password='admin123456', is_admin=True)
        self.user = User.objects.create_user(username='user_test', password='user123456')
        self.other = User.objects.create_user(username='other_test', password='user123456')

        self.room_type = RoomType.objects.create(name='标准间', price_per_night=Decimal('268.00'))
        self.room = Room.objects.create(room_no='201', room_type=self.room_type, floor=2)
        self.today = timezone.localdate()

    def auth(self, user=None):
        self.client.force_authenticate(user=user or self.user)
        return self.client

    def make_booking(self, status='pending', user=None):
        d_in = self.today + timedelta(days=1)
        return Booking.objects.create(
            booking_no=f'BK-{user.username if user else "u"}-{status}',
            user=user or self.user, room=self.room, room_type=self.room_type,
            check_in_date=d_in, check_out_date=d_in + timedelta(days=2), nights=2,
            total_amount=Decimal('536.00'), status=status,
        )


class PayAPITestCase(BasePaymentTestCase):
    """模拟支付 /api/payments/pay/"""

    url = '/api/payments/pay/'

    def test_pay_success(self):
        """支付成功：生成成功支付记录，订单转已支付"""
        booking = self.make_booking()
        self.auth()
        resp = self.client.post(self.url, {'booking_id': booking.pk, 'method': '微信支付'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['message'], '支付成功')

        payment = Payment.objects.get(booking=booking)
        self.assertEqual(payment.status, 'success')
        self.assertEqual(payment.method, '微信支付')
        self.assertEqual(payment.amount, Decimal('536.00'))
        self.assertTrue(payment.payment_no.startswith('PAY'))
        self.assertTrue(payment.transaction_id.startswith('TXN'))
        self.assertIsNotNone(payment.paid_at)

        booking.refresh_from_db()
        self.assertEqual(booking.status, 'paid')

    def test_pay_twice_rejected(self):
        """已支付订单不能重复支付：400"""
        booking = self.make_booking()
        self.auth()
        self.assertEqual(self.client.post(self.url, {'booking_id': booking.pk}, format='json').status_code, 200)
        resp = self.client.post(self.url, {'booking_id': booking.pk}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Payment.objects.filter(booking=booking).count(), 1)

    def test_pay_cancelled_booking_rejected(self):
        """已取消订单不能支付：400"""
        booking = self.make_booking(status='cancelled')
        self.auth()
        resp = self.client.post(self.url, {'booking_id': booking.pk}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_pay_others_booking_denied(self):
        """不能支付他人订单：403"""
        booking = self.make_booking(user=self.other)
        self.auth(self.user)
        resp = self.client.post(self.url, {'booking_id': booking.pk}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(Payment.objects.filter(booking=booking).exists())

    def test_admin_can_pay_for_user(self):
        """管理员可代用户支付（前台代付场景）"""
        booking = self.make_booking(user=self.other)
        self.auth(self.admin)
        resp = self.client.post(self.url, {'booking_id': booking.pk}, format='json')
        self.assertEqual(resp.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, 'paid')

    def test_pay_missing_booking_id(self):
        """缺少 booking_id：400"""
        self.auth()
        self.assertEqual(self.client.post(self.url, {}, format='json').status_code, 400)

    def test_pay_booking_not_found(self):
        """订单不存在：404"""
        self.auth()
        self.assertEqual(self.client.post(self.url, {'booking_id': 999999}, format='json').status_code, 404)

    def test_pay_requires_login(self):
        """未登录：401"""
        booking = self.make_booking()
        self.assertEqual(self.client.post(self.url, {'booking_id': booking.pk}, format='json').status_code, 401)


class AdminPaymentsAPITestCase(BasePaymentTestCase):
    """支付记录管理 /api/admin/payments/"""

    url = '/api/admin/payments/'

    def setUp(self):
        super().setUp()
        self.paid_booking = self.make_booking(status='paid')
        self.payment = Payment.objects.create(
            payment_no='PAY-1', booking=self.paid_booking, user=self.user,
            amount=Decimal('536.00'), status='success', paid_at=timezone.now(),
        )
        self.refunded = Payment.objects.create(
            payment_no='PAY-2', booking=self.make_booking(status='cancelled', user=self.other),
            user=self.other, amount=Decimal('536.00'), status='refunded',
            paid_at=timezone.now(), refunded_at=timezone.now(),
        )

    def test_normal_user_denied(self):
        """普通用户无权查看支付记录：403"""
        self.auth()
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_anonymous_denied(self):
        """未登录：401"""
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_admin_list_payments(self):
        """管理员查看支付记录列表"""
        self.auth(self.admin)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)
        self.assertIn('booking_no', resp.data[0])
        self.assertIn('status_display', resp.data[0])

    def test_filter_by_status(self):
        """按状态筛选（已退款）"""
        self.auth(self.admin)
        resp = self.client.get(self.url, {'status': 'refunded'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['payment_no'], 'PAY-2')
