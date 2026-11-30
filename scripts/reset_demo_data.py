# -*- coding: utf-8 -*-
"""
演示数据重置脚本（录制演示视频前使用）

作用：
  1. 清空订单、订单明细、入住登记、支付记录、操作日志
  2. 把客房物理状态恢复成 init_data.py 里的初始值
  3. 保留用户、房型、客房与图片，账号密码不变

用法（项目根目录下）：
  python scripts/reset_demo_data.py
"""
import os
import sys

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "hotel_manage.settings")
django.setup()

from django.db import transaction

from bookings.models import Booking, BookingDetail, CheckIn
from operations.models import OperationLog
from payments.models import Payment
from rooms.models import Room

# 与 init_data.py 保持一致的客房初始状态
ROOM_INIT_STATUS = {
    "101": ("available", ""),
    "102": ("available", ""),
    "103": ("maintenance", "空调维修中"),
    "104": ("available", ""),
    "201": ("available", ""),
    "202": ("available", ""),
    "203": ("available", ""),
    "204": ("available", ""),
    "205": ("disabled", "停用整改"),
    "206": ("available", ""),
    "301": ("available", ""),
    "302": ("available", ""),
    "303": ("available", ""),
    "304": ("available", ""),
}


@transaction.atomic
def main():
    counts = {
        "入住登记": CheckIn.objects.count(),
        "订单明细": BookingDetail.objects.count(),
        "支付记录": Payment.objects.count(),
        "订单": Booking.objects.count(),
        "操作日志": OperationLog.objects.count(),
    }

    # 外键为 PROTECT，必须先删子表再删订单
    CheckIn.objects.all().delete()
    BookingDetail.objects.all().delete()
    Payment.objects.all().delete()
    Booking.objects.all().delete()
    OperationLog.objects.all().delete()

    fixed = 0
    for room in Room.objects.all():
        target = ROOM_INIT_STATUS.get(room.room_no)
        if target and (room.status, room.remark) != target:
            room.status, room.remark = target
            room.save(update_fields=["status", "remark"])
            fixed += 1

    print("已清理：")
    for k, v in counts.items():
        print(f"  {k}: {v} 条")
    print(f"客房状态复位：{fixed} 间")
    print("用户、房型、客房基础数据保留。")


if __name__ == "__main__":
    main()
