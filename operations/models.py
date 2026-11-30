from django.conf import settings
from django.db import models


class OperationLog(models.Model):
    """操作日志表"""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='操作人', on_delete=models.SET_NULL, null=True, blank=True, related_name='operation_logs')
    action = models.CharField('操作类型', max_length=50)
    target = models.CharField('操作对象', max_length=200, blank=True)
    detail = models.TextField('详情', blank=True)
    ip = models.GenericIPAddressField('IP地址', null=True, blank=True)
    created_at = models.DateTimeField('操作时间', auto_now_add=True)

    class Meta:
        db_table = 'operations_operationlog'
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at'], name='idx_log_user_time'),
        ]

    def __str__(self):
        return f'{self.action}-{self.target}'
