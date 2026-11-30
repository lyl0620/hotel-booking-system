"""
预订联系人信息（联系电话 / 入住人数 / 备注）测试

独立成文件，避免与 bookings/tests.py 中的用例重复初始化逻辑。
运行：python manage.py test bookings.test_booking_info
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking
from rooms.models import Room, RoomType

User = get_user_model()


class BookingContactInfoTestCase(TestCase):
    """POST /api/bookings/create/ 的联系人字段读写与校验"""

    def setUp(self):
        self.user = User.objects.create_user(username='bk_contact', password='user123456')
        self.rtype = RoomType.objects.create(
            name='标准间', price_per_night=268, bed_type='双床', area='25', max_people=2,
        )
        self.room = Room.objects.create(room_no='901', room_type=self.rtype, floor=9, status='available')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        today = timezone.localdate()
        self.check_in = (today + timedelta(days=1)).isoformat()
        self.check_out = (today + timedelta(days=3)).isoformat()

    def _post(self, **extra):
        payload = {
            'room_id': self.room.pk,
            'check_in_date': self.check_in,
            'check_out_date': self.check_out,
        }
        payload.update(extra)
        return self.client.post('/api/bookings/create/', payload, format='json')

    def test_contact_info_saved(self):
        """填写的信息落库，并随响应返回"""
        resp = self._post(contact_phone='13800138000', guests=2, remark='高层、安静房间')
        self.assertEqual(resp.status_code, 201)
        booking = Booking.objects.get(pk=resp.data['id'])
        self.assertEqual(booking.contact_phone, '13800138000')
        self.assertEqual(booking.guests, 2)
        self.assertEqual(booking.remark, '高层、安静房间')
        self.assertEqual(resp.data['contact_phone'], '13800138000')
        self.assertEqual(resp.data['guests'], 2)

    def test_defaults_when_omitted(self):
        """不传时给默认值：人数 1、电话与备注为空串"""
        resp = self._post()
        self.assertEqual(resp.status_code, 201)
        booking = Booking.objects.get(pk=resp.data['id'])
        self.assertEqual(booking.guests, 1)
        self.assertEqual(booking.contact_phone, '')
        self.assertEqual(booking.remark, '')

    def test_invalid_phone_rejected(self):
        """电话含非法字符：400"""
        resp = self._post(contact_phone='not-a-phone')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('联系电话', resp.data['detail'])
        self.assertEqual(Booking.objects.count(), 0)

    def test_guests_over_max_people_rejected(self):
        """入住人数超过房型上限：400"""
        resp = self._post(guests=3)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('最多入住', resp.data['detail'])

    def test_guests_zero_rejected(self):
        """入住人数小于 1：400"""
        resp = self._post(guests=0)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('入住人数', resp.data['detail'])

    def test_remark_too_long_rejected(self):
        """备注超过 255 字：400"""
        resp = self._post(remark='备' * 256)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('备注', resp.data['detail'])
