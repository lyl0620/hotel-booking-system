from rest_framework.permissions import BasePermission


class IsAdminUser(BasePermission):
    """自定义管理员权限：必须登录且 is_admin=True"""
    message = '需要管理员权限'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, 'is_admin', False)
        )
