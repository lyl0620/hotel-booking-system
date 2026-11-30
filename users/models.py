from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """用户表：继承 AbstractUser，扩展普通用户/管理员字段"""
    real_name = models.CharField('真实姓名', max_length=50, blank=True)
    phone = models.CharField('手机号', max_length=20, blank=True, db_index=True)
    avatar = models.ImageField('头像', upload_to='avatars/', null=True, blank=True)
    is_admin = models.BooleanField('是否管理员', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'users_user'
        verbose_name = '用户'
        verbose_name_plural = '用户'
        indexes = [
            models.Index(fields=['is_admin'], name='idx_user_is_admin'),
        ]

    def __str__(self):
        return self.username
