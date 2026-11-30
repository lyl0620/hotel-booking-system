"""
users 应用单元测试
覆盖：用户注册、登录（JWT）、个人资料、管理员用户管理、权限隔离、JWT 刷新
运行：python manage.py test users
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

User = get_user_model()


class BaseAPITestCase(TestCase):
    """公共测试基类：创建管理员、普通用户与已认证客户端"""

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin_test', password='admin123456',
            real_name='测试管理员', phone='13800000000', is_admin=True,
        )
        self.user = User.objects.create_user(
            username='user_test', password='user123456',
            real_name='测试用户', phone='13900000001',
        )
        self.other_user = User.objects.create_user(
            username='other_test', password='user123456',
        )

    def auth(self, user=None):
        """以指定用户身份认证"""
        self.client.force_authenticate(user=user or self.user)
        return self.client


class RegisterAPITestCase(BaseAPITestCase):
    """注册接口 /api/auth/register/"""

    url = '/api/auth/register/'

    def test_register_success(self):
        """正常注册：201，密码加密存储，返回内容不含密码"""
        resp = self.client.post(self.url, {
            'username': 'new_user', 'password': 'new123456',
            'real_name': '新用户', 'phone': '13700000000',
        }, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['message'], '注册成功')
        self.assertEqual(resp.data['user']['username'], 'new_user')
        self.assertNotIn('password', resp.data['user'])

        created = User.objects.get(username='new_user')
        self.assertNotEqual(created.password, 'new123456')          # 已哈希
        self.assertTrue(created.check_password('new123456'))        # 可校验
        self.assertFalse(created.is_admin)                          # 默认非管理员

    def test_register_duplicate_username(self):
        """用户名重复：400"""
        resp = self.client.post(self.url, {'username': 'user_test', 'password': 'abc123456'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('username', resp.data)

    def test_register_password_too_short(self):
        """密码少于 6 位：400"""
        resp = self.client.post(self.url, {'username': 'short_pwd', 'password': '123'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('password', resp.data)

    def test_register_without_username(self):
        """缺少用户名：400"""
        resp = self.client.post(self.url, {'password': 'abc123456'}, format='json')
        self.assertEqual(resp.status_code, 400)


class LoginAPITestCase(BaseAPITestCase):
    """登录接口 /api/auth/login/"""

    url = '/api/auth/login/'

    def test_login_success_returns_jwt(self):
        """登录成功：返回 access/refresh 与用户信息"""
        resp = self.client.post(self.url, {'username': 'user_test', 'password': 'user123456'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('access', resp.data)
        self.assertIn('refresh', resp.data)
        self.assertEqual(resp.data['user']['username'], 'user_test')
        self.assertFalse(resp.data['user']['is_admin'])

    def test_admin_login_flag(self):
        """管理员登录：is_admin=True"""
        resp = self.client.post(self.url, {'username': 'admin_test', 'password': 'admin123456'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['user']['is_admin'])

    def test_login_wrong_password(self):
        """密码错误：401"""
        resp = self.client.post(self.url, {'username': 'user_test', 'password': 'wrong-password'}, format='json')
        self.assertEqual(resp.status_code, 401)

    def test_login_missing_fields(self):
        """用户名或密码为空：400"""
        resp = self.client.post(self.url, {'username': 'user_test'}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_login_inactive_user(self):
        """禁用账号无法登录：401（Django 认证后端直接拒绝）"""
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])
        resp = self.client.post(self.url, {'username': 'user_test', 'password': 'user123456'}, format='json')
        self.assertEqual(resp.status_code, 401)


class JWTRefreshAPITestCase(BaseAPITestCase):
    """JWT 刷新接口 /api/auth/refresh/"""

    def test_refresh_token_returns_new_access(self):
        """用 refresh 换取新的 access，并可访问受保护接口"""
        login = self.client.post('/api/auth/login/', {'username': 'user_test', 'password': 'user123456'}, format='json')
        refresh = login.data['refresh']
        resp = self.client.post('/api/auth/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('access', resp.data)

        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + resp.data['access'])
        profile = self.client.get('/api/my/profile/')
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data['username'], 'user_test')

    def test_refresh_with_invalid_token(self):
        """非法 refresh：401"""
        resp = self.client.post('/api/auth/refresh/', {'refresh': 'not-a-token'}, format='json')
        self.assertEqual(resp.status_code, 401)


class ProfileAPITestCase(BaseAPITestCase):
    """个人资料接口 /api/my/profile/"""

    url = '/api/my/profile/'

    def test_profile_requires_login(self):
        """未登录：401"""
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 401)

    def test_get_own_profile(self):
        """查看本人资料"""
        self.auth()
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['username'], 'user_test')
        self.assertEqual(resp.data['real_name'], '测试用户')

    def test_update_own_profile(self):
        """修改本人资料"""
        self.auth()
        resp = self.client.put(self.url, {'real_name': '新姓名', 'phone': '13600000000'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.real_name, '新姓名')
        self.assertEqual(self.user.phone, '13600000000')

    def test_cannot_escalate_to_admin(self):
        """普通用户不能通过资料接口把自己提升为管理员"""
        self.auth()
        resp = self.client.put(self.url, {'is_admin': True}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_admin)


class AdminUserAPITestCase(BaseAPITestCase):
    """管理员用户管理接口 /api/admin/users/"""

    url = '/api/admin/users/'

    def test_anonymous_denied(self):
        """未登录：401"""
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_normal_user_denied(self):
        """普通用户访问管理接口：403"""
        self.auth(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_admin_list_users(self):
        """管理员查看用户列表"""
        self.auth(self.admin)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(len(resp.data), 3)

    def test_admin_search_by_keyword(self):
        """管理员按用户名搜索"""
        self.auth(self.admin)
        resp = self.client.get(self.url, {'keyword': 'other'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['username'], 'other_test')

    def test_admin_update_user_status(self):
        """管理员禁用用户"""
        self.auth(self.admin)
        resp = self.client.put(f'{self.url}{self.user.pk}/', {'is_active': False}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_admin_update_nonexistent_user(self):
        """用户不存在：404"""
        self.auth(self.admin)
        resp = self.client.put(f'{self.url}999999/', {'real_name': 'x'}, format='json')
        self.assertEqual(resp.status_code, 404)
