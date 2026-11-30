"""
rooms 应用单元测试
覆盖：客房列表筛选、空闲客房查询、客房详情、管理员房型/客房/图片管理、权限隔离
运行：python manage.py test rooms
"""
import io
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from bookings.models import Booking
from operations.models import OperationLog
from rooms.models import Room, RoomImage, RoomType

User = get_user_model()


def make_png(name='test.png'):
    """用 Pillow 生成一张真实可解码的 PNG，避免伪造字节导致 ImageField 校验失败"""
    buf = io.BytesIO()
    Image.new('RGB', (8, 8), (30, 58, 95)).save(buf, format='PNG')
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type='image/png')


class BaseRoomTestCase(TestCase):
    """公共测试数据：1 个管理员、2 个普通用户、3 种房型、4 间客房"""

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username='admin_test', password='admin123456', is_admin=True)
        self.user = User.objects.create_user(username='user_test', password='user123456')

        self.single = RoomType.objects.create(name='单人间', price_per_night=158, bed_type='1.5m', max_people=1)
        self.standard = RoomType.objects.create(name='标准间', price_per_night=268, bed_type='1.2m×2', max_people=2)
        self.luxury = RoomType.objects.create(name='豪华间', price_per_night=468, bed_type='2.0m', max_people=3)

        self.room101 = Room.objects.create(room_no='101', room_type=self.single, floor=1)
        self.room102 = Room.objects.create(room_no='102', room_type=self.single, floor=1)
        self.room201 = Room.objects.create(room_no='201', room_type=self.standard, floor=2)
        self.room301 = Room.objects.create(room_no='301', room_type=self.luxury, floor=3,
                                           status='maintenance', remark='空调维修')

        self.today = timezone.localdate()

    def auth(self, user=None):
        self.client.force_authenticate(user=user or self.user)
        return self.client

    def make_booking(self, room=None, status='paid', start_offset=1, nights=2):
        """直接创建订单，用于构造日期占用场景"""
        room = room or self.room101
        d_in = self.today + timedelta(days=start_offset)
        d_out = d_in + timedelta(days=nights)
        return Booking.objects.create(
            booking_no=f'BK{room.room_no}{start_offset}{nights}{status}',
            user=self.user, room=room, room_type=room.room_type,
            check_in_date=d_in, check_out_date=d_out, nights=nights,
            total_amount=room.room_type.price_per_night * nights, status=status,
        )


class RoomListAPITestCase(BaseRoomTestCase):
    """客房列表 /api/rooms/list/"""

    url = '/api/rooms/list/'

    def test_anonymous_can_list_rooms(self):
        """游客可浏览客房列表"""
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 4)
        self.assertIn('room_type_name', resp.data[0])

    def test_filter_by_room_type_id(self):
        """按房型 ID 筛选"""
        resp = self.client.get(self.url, {'room_type': self.single.id})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual({r['room_no'] for r in resp.data}, {'101', '102'})

    def test_filter_by_room_type_name(self):
        """按房型名称筛选"""
        resp = self.client.get(self.url, {'room_type': '豪华间'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)

    def test_filter_by_price_range(self):
        """按价格区间筛选"""
        resp = self.client.get(self.url, {'min_price': 200, 'max_price': 300})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual({r['room_no'] for r in resp.data}, {'201'})

    def test_filter_by_dates_excludes_booked_room(self):
        """按日期筛选：已占用客房不出现在列表中"""
        self.make_booking(room=self.room101, status='paid', start_offset=1, nights=2)
        d_in = (self.today + timedelta(days=1)).isoformat()
        d_out = (self.today + timedelta(days=3)).isoformat()
        resp = self.client.get(self.url, {'check_in_date': d_in, 'check_out_date': d_out})
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('101', {r['room_no'] for r in resp.data})
        self.assertIn('102', {r['room_no'] for r in resp.data})

    def test_filter_by_dates_invalid_format(self):
        """日期格式错误：400"""
        resp = self.client.get(self.url, {'check_in_date': '2026/01/01', 'check_out_date': '2026-01-03'})
        self.assertEqual(resp.status_code, 400)


class RoomAvailableAPITestCase(BaseRoomTestCase):
    """空闲客房查询 /api/rooms/available/"""

    url = '/api/rooms/available/'

    def test_missing_params(self):
        """缺少日期参数：400"""
        self.assertEqual(self.client.get(self.url).status_code, 400)

    def test_invalid_date_range(self):
        """退房日期不晚于入住日期：400"""
        d = self.today.isoformat()
        resp = self.client.get(self.url, {'check_in_date': d, 'check_out_date': d})
        self.assertEqual(resp.status_code, 400)

    def test_available_excludes_maintenance_room(self):
        """维修中的客房不参与空闲查询"""
        d_in = (self.today + timedelta(days=5)).isoformat()
        d_out = (self.today + timedelta(days=7)).isoformat()
        resp = self.client.get(self.url, {'check_in_date': d_in, 'check_out_date': d_out})
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('301', {r['room_no'] for r in resp.data})

    def test_available_excludes_booked_room(self):
        """已被预订的客房在重叠日期内不可用"""
        self.make_booking(room=self.room101, status='paid', start_offset=5, nights=2)
        d_in = (self.today + timedelta(days=6)).isoformat()
        d_out = (self.today + timedelta(days=8)).isoformat()
        resp = self.client.get(self.url, {'check_in_date': d_in, 'check_out_date': d_out})
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('101', {r['room_no'] for r in resp.data})
        self.assertIn('102', {r['room_no'] for r in resp.data})

    def test_available_after_checkout_date(self):
        """占用区间结束后（退房当天可入住）客房重新可用"""
        self.make_booking(room=self.room101, status='paid', start_offset=5, nights=2)
        d_in = (self.today + timedelta(days=7)).isoformat()
        d_out = (self.today + timedelta(days=9)).isoformat()
        resp = self.client.get(self.url, {'check_in_date': d_in, 'check_out_date': d_out})
        self.assertEqual(resp.status_code, 200)
        self.assertIn('101', {r['room_no'] for r in resp.data})

    def test_cancelled_booking_not_blocking(self):
        """已取消订单不占用房间"""
        self.make_booking(room=self.room101, status='cancelled', start_offset=5, nights=2)
        d_in = (self.today + timedelta(days=5)).isoformat()
        d_out = (self.today + timedelta(days=7)).isoformat()
        resp = self.client.get(self.url, {'check_in_date': d_in, 'check_out_date': d_out})
        self.assertEqual(resp.status_code, 200)
        self.assertIn('101', {r['room_no'] for r in resp.data})


class RoomDetailAPITestCase(BaseRoomTestCase):
    """客房详情 /api/rooms/<pk>/"""

    def test_anonymous_allowed(self):
        """未登录也可查看客房详情（公开信息，未登录用户先看房再登录下单）"""
        resp = self.client.get(f'/api/rooms/{self.room101.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['room_no'], '101')
        self.assertEqual(float(resp.data['room_type_price']), 158.0)

    def test_get_room_detail(self):
        """登录后可查看详情，含房型价格与图片列表"""
        self.auth()
        resp = self.client.get(f'/api/rooms/{self.room101.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['room_no'], '101')
        self.assertEqual(resp.data['room_type_name'], '单人间')
        self.assertEqual(float(resp.data['room_type_price']), 158.0)
        self.assertIsInstance(resp.data['images'], list)

    def test_room_not_found(self):
        """客房不存在：404"""
        self.auth()
        resp = self.client.get('/api/rooms/999999/')
        self.assertEqual(resp.status_code, 404)


class AdminRoomTypeAPITestCase(BaseRoomTestCase):
    """管理员房型管理 /api/admin/room-types/"""

    url = '/api/admin/room-types/'

    def test_normal_user_denied(self):
        """普通用户无权管理房型：403"""
        self.auth(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_create_room_type(self):
        """管理员新建房型并自动记录操作日志"""
        self.auth(self.admin)
        resp = self.client.post(self.url, {
            'name': '亲子间', 'price_per_night': '358.00', 'bed_type': '1.5m+1.2m',
            'area': '32㎡', 'max_people': 3, 'description': '适合家庭出行',
        }, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(RoomType.objects.filter(name='亲子间').exists())
        self.assertTrue(OperationLog.objects.filter(action='create', target='RoomType').exists())

    def test_create_duplicate_room_type(self):
        """房型名称重复：400"""
        self.auth(self.admin)
        resp = self.client.post(self.url, {'name': '单人间', 'price_per_night': '158.00'}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_update_room_type_price(self):
        """修改房型价格"""
        self.auth(self.admin)
        resp = self.client.put(f'{self.url}{self.single.pk}/', {'price_per_night': '188.00'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.single.refresh_from_db()
        self.assertEqual(float(self.single.price_per_night), 188.0)

    def test_delete_room_type_with_rooms_blocked(self):
        """房型下存在客房时禁止删除：400"""
        self.auth(self.admin)
        resp = self.client.delete(f'{self.url}{self.single.pk}/')
        self.assertEqual(resp.status_code, 400)
        self.assertTrue(RoomType.objects.filter(pk=self.single.pk).exists())

    def test_delete_empty_room_type(self):
        """空房型可删除：200"""
        empty = RoomType.objects.create(name='钟点房', price_per_night=88)
        self.auth(self.admin)
        resp = self.client.delete(f'{self.url}{empty.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(RoomType.objects.filter(pk=empty.pk).exists())

    def test_room_type_not_found(self):
        """房型不存在：404"""
        self.auth(self.admin)
        resp = self.client.put(f'{self.url}999999/', {'price_per_night': '1.00'}, format='json')
        self.assertEqual(resp.status_code, 404)


class AdminRoomAPITestCase(BaseRoomTestCase):
    """管理员客房管理 /api/admin/rooms/"""

    url = '/api/admin/rooms/'

    def test_create_room(self):
        """管理员新建客房"""
        self.auth(self.admin)
        resp = self.client.post(self.url, {
            'room_no': '401', 'room_type': self.luxury.id, 'floor': 4, 'status': 'available',
        }, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(Room.objects.filter(room_no='401').exists())

    def test_create_duplicate_room_no(self):
        """房间号重复：400"""
        self.auth(self.admin)
        resp = self.client.post(self.url, {'room_no': '101', 'room_type': self.single.id}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_update_room_status(self):
        """修改客房物理状态为维修"""
        self.auth(self.admin)
        resp = self.client.put(f'{self.url}{self.room102.pk}/', {'status': 'maintenance'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.room102.refresh_from_db()
        self.assertEqual(self.room102.status, 'maintenance')

    def test_list_filter_by_status(self):
        """按状态筛选客房"""
        self.auth(self.admin)
        resp = self.client.get(self.url, {'status': 'maintenance'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual({r['room_no'] for r in resp.data}, {'301'})

    def test_delete_room_with_booking_blocked(self):
        """客房存在订单时禁止删除：400"""
        self.make_booking(room=self.room101, status='paid')
        self.auth(self.admin)
        resp = self.client.delete(f'{self.url}{self.room101.pk}/')
        self.assertEqual(resp.status_code, 400)
        self.assertTrue(Room.objects.filter(pk=self.room101.pk).exists())

    def test_delete_room_without_booking(self):
        """无订单的客房可删除：200"""
        self.auth(self.admin)
        resp = self.client.delete(f'{self.url}{self.room102.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Room.objects.filter(pk=self.room102.pk).exists())


class RoomImageAPITestCase(BaseRoomTestCase):
    """客房图片上传与删除"""

    def setUp(self):
        super().setUp()
        self.media_dir = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media_dir)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media_dir, ignore_errors=True)
        super().tearDown()

    def test_upload_primary_image(self):
        """上传主图后旧主图自动取消，且新图为唯一主图"""
        old = RoomImage.objects.create(
            room=self.room101, is_primary=True,
            image=make_png('old.png'),
        )
        self.auth(self.admin)
        resp = self.client.post(
            f'/api/admin/rooms/{self.room101.pk}/images/',
            {'image': make_png('new.png'), 'is_primary': True},
            format='multipart',
        )
        self.assertEqual(resp.status_code, 201)
        old.refresh_from_db()
        self.assertFalse(old.is_primary)
        self.assertEqual(RoomImage.objects.filter(room=self.room101, is_primary=True).count(), 1)

    def test_upload_without_image(self):
        """未选择图片：400"""
        self.auth(self.admin)
        resp = self.client.post(f'/api/admin/rooms/{self.room101.pk}/images/', {}, format='multipart')
        self.assertEqual(resp.status_code, 400)

    def test_delete_image(self):
        """删除客房图片：200"""
        img = RoomImage.objects.create(
            room=self.room101,
            image=make_png('del.png'),
        )
        self.auth(self.admin)
        resp = self.client.delete(f'/api/admin/images/{img.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(RoomImage.objects.filter(pk=img.pk).exists())

    def test_normal_user_cannot_upload(self):
        """普通用户不能上传图片：403"""
        self.auth(self.user)
        resp = self.client.post(
            f'/api/admin/rooms/{self.room101.pk}/images/',
            {'image': make_png('x.png')},
            format='multipart',
        )
        self.assertEqual(resp.status_code, 403)
