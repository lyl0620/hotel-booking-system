"""
operations 应用单元测试
覆盖：操作日志自动记录、日志查询接口、按动作筛选、权限隔离、排序
运行：python manage.py test operations
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from operations.models import OperationLog
from operations.views import log_operation
from rooms.models import RoomType

User = get_user_model()


class LogOperationTestCase(TestCase):
    """日志写入工具函数 log_operation"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='user_test', password='user123456')

    def test_log_operation_creates_record(self):
        """调用后生成一条日志，字段正确"""
        log_operation(self.user, 'create', 'RoomType', '新建房型：单人间', ip='127.0.0.1')
        log = OperationLog.objects.get()
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.action, 'create')
        self.assertEqual(log.target, 'RoomType')
        self.assertEqual(log.detail, '新建房型：单人间')
        self.assertEqual(log.ip, '127.0.0.1')
        self.assertIsNotNone(log.created_at)

    def test_log_operation_without_user(self):
        """无操作人（系统任务）也可写入，user 为空"""
        log_operation(None, 'init', '系统', '初始化数据')
        log = OperationLog.objects.get()
        self.assertIsNone(log.user)
        self.assertEqual(log.action, 'init')

    def test_log_operation_never_raises(self):
        """日志写入异常不影响主业务（传入非法 action 长度不报错）"""
        try:
            log_operation(self.user, 'x' * 100, 'T', 'D')
        except Exception as exc:  # pragma: no cover
            self.fail(f'log_operation 不应抛出异常：{exc}')

    def test_admin_action_creates_log(self):
        """管理端写操作自动记录日志（以新建房型为例）"""
        admin = User.objects.create_user(username='admin_test', password='admin123456', is_admin=True)
        self.client.force_authenticate(user=admin)
        resp = self.client.post('/api/admin/room-types/',
                                {'name': '亲子间', 'price_per_night': '358.00'}, format='json')
        self.assertEqual(resp.status_code, 201)
        log = OperationLog.objects.filter(action='create', target='RoomType').first()
        self.assertIsNotNone(log)
        self.assertEqual(log.user, admin)
        self.assertIn('亲子间', log.detail)
        self.assertTrue(RoomType.objects.filter(name='亲子间').exists())


class AdminLogsAPITestCase(TestCase):
    """操作日志查询 /api/admin/logs/"""

    url = '/api/admin/logs/'

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username='admin_test', password='admin123456', is_admin=True)
        self.user = User.objects.create_user(username='user_test', password='user123456')
        for i in range(3):
            OperationLog.objects.create(user=self.admin, action='create', target='RoomType', detail=f'新建房型{i}')
        OperationLog.objects.create(user=self.admin, action='delete', target='Room', detail='删除客房101')

    def test_anonymous_denied(self):
        """未登录：401"""
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_normal_user_denied(self):
        """普通用户无权查看日志：403"""
        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_admin_list_logs(self):
        """管理员可查看日志，含操作人信息"""
        self.client.force_authenticate(user=self.admin)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 4)
        self.assertEqual(resp.data[0]['user_name'], 'admin_test')

    def test_filter_by_action(self):
        """按操作类型筛选"""
        self.client.force_authenticate(user=self.admin)
        resp = self.client.get(self.url, {'action': 'delete'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['action'], 'delete')

    def test_logs_ordered_by_time_desc(self):
        """日志按时间倒序返回（最新在前）"""
        self.client.force_authenticate(user=self.admin)
        resp = self.client.get(self.url)
        ids = [log['id'] for log in resp.data]
        self.assertEqual(ids, sorted(ids, reverse=True))
