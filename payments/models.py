from django.conf import settings
from django.db import models

from bookings.models import Booking


class Payment(models.Model):
    """支付记录表"""
    STATUS_CHOICES = [
        ('pending', '待支付'),
        ('success', '成功'),
        ('failed', '失败'),
        ('refunded', '已退款'),
    ]
    payment_no = models.CharField('支付单号', max_length=32, unique=True)
    booking = models.ForeignKey(Booking, verbose_name='订单', on_delete=models.PROTECT, related_name='payments')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='用户', on_delete=models.PROTECT, related_name='payments')
    amount = models.DecimalField('支付金额', max_digits=10, decimal_places=2)
    method = models.CharField('支付方式', max_length=20, default='模拟支付')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    transaction_id = models.CharField('交易流水号', max_length=64, blank=True)
    paid_at = models.DateTimeField('支付时间', null=True, blank=True)
    refunded_at = models.DateTimeField('退款时间', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        db_table = 'payments_payment'
        verbose_name = '支付记录'
        verbose_name_plural = '支付记录'
        indexes = [
            models.Index(fields=['booking', 'status'], name='idx_pay_booking_status'),
        ]

    def __str__(self):
        return self.payment_no
