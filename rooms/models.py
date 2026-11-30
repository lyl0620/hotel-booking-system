from django.db import models


class RoomType(models.Model):
    """房型表"""
    name = models.CharField('房型名称', max_length=50, unique=True)
    description = models.TextField('房型描述', blank=True)
    price_per_night = models.DecimalField('每晚价格', max_digits=10, decimal_places=2)
    bed_type = models.CharField('床型', max_length=50, blank=True)
    area = models.CharField('面积', max_length=50, blank=True)
    max_people = models.PositiveIntegerField('最大入住人数', default=2)
    image = models.ImageField('房型图片', upload_to='room_types/', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'rooms_roomtype'
        verbose_name = '房型'
        verbose_name_plural = '房型'
        ordering = ['price_per_night']

    def __str__(self):
        return self.name


class Room(models.Model):
    """客房表：物理房间"""
    STATUS_CHOICES = [
        ('available', '空闲'),
        ('maintenance', '维修'),
        ('disabled', '停用'),
    ]
    room_no = models.CharField('房间号', max_length=20, unique=True)
    room_type = models.ForeignKey(RoomType, verbose_name='房型', on_delete=models.PROTECT, related_name='rooms')
    floor = models.PositiveIntegerField('楼层', default=1)
    status = models.CharField('物理状态', max_length=20, choices=STATUS_CHOICES, default='available', db_index=True)
    remark = models.CharField('备注', max_length=200, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'rooms_room'
        verbose_name = '客房'
        verbose_name_plural = '客房'
        indexes = [
            models.Index(fields=['room_type', 'status'], name='idx_room_type_status'),
        ]

    def __str__(self):
        return self.room_no


class RoomImage(models.Model):
    """客房图片表"""
    room = models.ForeignKey(Room, verbose_name='客房', on_delete=models.CASCADE, related_name='images')
    image = models.ImageField('图片', upload_to='room_images/')
    is_primary = models.BooleanField('是否主图', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'rooms_roomimage'
        verbose_name = '客房图片'
        verbose_name_plural = '客房图片'

    def __str__(self):
        return f'{self.room.room_no} 图片'
