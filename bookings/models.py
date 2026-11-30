from django.conf import settings
from django.db import models

from rooms.models import Room, RoomType


class Booking(models.Model):
    """预订订单表：订单状态机"""
    STATUS_CHOICES = [
        ('pending', '待支付'),
        ('paid', '已支付'),
        ('cancelled', '已取消'),
        ('checked_in', '已入住'),
        ('completed', '已完成'),
        ('refunded', '已退款'),
    ]
    booking_no = models.CharField('订单号', max_length=32, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='用户', on_delete=models.PROTECT, related_name='bookings')
    room = models.ForeignKey(Room, verbose_name='客房', on_delete=models.PROTECT, related_name='bookings')
    room_type = models.ForeignKey(RoomType, verbose_name='房型', on_delete=models.PROTECT, related_name='bookings')
    check_in_date = models.DateField('入住日期')
    check_out_date = models.DateField('退房日期')
    nights = models.PositiveIntegerField('入住晚数')
    total_amount = models.DecimalField('订单总额', max_digits=10, decimal_places=2)
    contact_phone = models.CharField('联系电话', max_length=20, blank=True, default='')
    guests = models.PositiveSmallIntegerField('入住人数', default=1)
    remark = models.CharField('备注', max_length=255, blank=True, default='')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        db_table = 'bookings_booking'
        verbose_name = '预订订单'
        verbose_name_plural = '预订订单'
        indexes = [
            models.Index(fields=['user', 'status'], name='idx_booking_user_status'),
            models.Index(fields=['check_in_date', 'check_out_date'], name='idx_booking_dates'),
            models.Index(fields=['room', 'check_in_date', 'check_out_date'], name='idx_booking_room_dates'),
        ]

    def __str__(self):
        return self.booking_no


class BookingDetail(models.Model):
    """订单明细表"""
    booking = models.ForeignKey(Booking, verbose_name='订单', on_delete=models.CASCADE, related_name='details')
    room = models.ForeignKey(Room, verbose_name='客房', on_delete=models.PROTECT)
    room_type = models.ForeignKey(RoomType, verbose_name='房型', on_delete=models.PROTECT)
    unit_price = models.DecimalField('单价', max_digits=10, decimal_places=2)
    nights = models.PositiveIntegerField('晚数')
    subtotal = models.DecimalField('小计', max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'bookings_bookingdetail'
        verbose_name = '订单明细'
        verbose_name_plural = '订单明细'

    def __str__(self):
        return f'{self.booking.booking_no}-{self.room.room_no}'


class CheckIn(models.Model):
    """入住记录表"""
    STATUS_CHOICES = [
        ('checked_in', '已入住'),
        ('checked_out', '已退房'),
        ('completed', '已完成'),
    ]
    booking = models.ForeignKey(Booking, verbose_name='订单', on_delete=models.PROTECT, related_name='check_ins')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='客户', on_delete=models.PROTECT, related_name='check_ins')
    room = models.ForeignKey(Room, verbose_name='客房', on_delete=models.PROTECT, related_name='check_ins')
    check_in_time = models.DateTimeField('入住时间', null=True, blank=True)
    check_out_time = models.DateTimeField('退房时间', null=True, blank=True)
    actual_nights = models.PositiveIntegerField('实际晚数', default=0)
    actual_amount = models.DecimalField('实际金额', max_digits=10, decimal_places=2, default=0)
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='操作员', on_delete=models.PROTECT, related_name='operated_check_ins', null=True, blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='checked_in')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        db_table = 'bookings_checkin'
        verbose_name = '入住记录'
        verbose_name_plural = '入住记录'

    def __str__(self):
        return f'{self.booking.booking_no}-{self.room.room_no}'
