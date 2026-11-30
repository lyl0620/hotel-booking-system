"""
酒店客房预订管理系统 - 数据初始化脚本
用法：python manage.py shell < scripts/init_data.py
或：python scripts/init_data.py（需在项目根目录且已配置 Django 环境）

幂等设计：已存在的数据不会重复创建，可安全重复执行。
"""
import os
import sys
import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hotel_manage.settings')
django.setup()

from django.contrib.auth import get_user_model
from rooms.models import RoomType, Room
from operations.models import OperationLog

User = get_user_model()


def create_users():
    """创建管理员与测试用户"""
    admin, created = User.objects.get_or_create(
        username='admin',
        defaults=dict(
            real_name='系统管理员',
            phone='13800000000',
            email='admin@hotel.com',
            is_admin=True,
            is_staff=True,
            is_superuser=True,
        ),
    )
    if created:
        admin.set_password('admin123')
        admin.save()
        print(f'[created] 管理员 admin/admin123 (is_admin=True)')
    else:
        print(f'[exists] 管理员 admin')

    test_users = [
        ('test01', '测试用户一', '13900000001', 'test01@hotel.com'),
        ('test02', '测试用户二', '13900000002', 'test02@hotel.com'),
    ]
    for username, real_name, phone, email in test_users:
        user, created = User.objects.get_or_create(
            username=username,
            defaults=dict(real_name=real_name, phone=phone, email=email, is_admin=False),
        )
        if created:
            user.set_password('test123456')
            user.save()
            print(f'[created] 测试用户 {username}/test123456')
        else:
            print(f'[exists] 测试用户 {username}')


def create_room_types():
    """创建 3 种房型"""
    room_types = [
        dict(name='单人间', description='经济实惠的单人客房，适合商务出差', price_per_night=158.00,
             bed_type='1.5m 单人床', area='18㎡', max_people=1),
        dict(name='标准间', description='舒适标准双人房，配备两张单人床', price_per_night=268.00,
             bed_type='1.2m 单人床×2', area='28㎡', max_people=2),
        dict(name='豪华间', description='高端豪华大床房，视野开阔', price_per_night=468.00,
             bed_type='2.0m 大床', area='42㎡', max_people=3),
    ]
    created_map = {}
    for rt in room_types:
        obj, created = RoomType.objects.get_or_create(name=rt['name'], defaults=rt)
        created_map[rt['name']] = obj
        print(f"[{'created' if created else 'exists'}] 房型 {rt['name']} ¥{rt['price_per_night']}")
    return created_map


def create_rooms(room_types):
    """创建 10+ 间客房（含维修/停用示例）"""
    plan = [
        # (房型名, 房间号, 楼层, 状态, 备注)
        ('单人间', '101', 1, 'available', ''),
        ('单人间', '102', 1, 'available', ''),
        ('单人间', '103', 1, 'maintenance', '空调维修中'),
        ('单人间', '104', 1, 'available', ''),
        ('标准间', '201', 2, 'available', ''),
        ('标准间', '202', 2, 'available', ''),
        ('标准间', '203', 2, 'available', ''),
        ('标准间', '204', 2, 'available', ''),
        ('标准间', '205', 2, 'disabled', '停用整改'),
        ('标准间', '206', 2, 'available', ''),
        ('豪华间', '301', 3, 'available', ''),
        ('豪华间', '302', 3, 'available', ''),
        ('豪华间', '303', 3, 'available', ''),
        ('豪华间', '304', 3, 'available', ''),
    ]
    for name, room_no, floor, status, remark in plan:
        _, created = Room.objects.get_or_create(
            room_no=room_no,
            defaults=dict(room_type=room_types[name], floor=floor, status=status, remark=remark),
        )
        print(f"[{'created' if created else 'exists'}] 客房 {room_no} ({name}/{status})")


def create_logs():
    """写入一条系统初始化操作日志"""
    if not OperationLog.objects.exists():
        admin = User.objects.filter(username='admin').first()
        OperationLog.objects.create(
            user=admin,
            action='init',
            target='系统',
            detail='执行 scripts/init_data.py 初始化基础数据',
        )
        print('[created] 操作日志：系统初始化')
    else:
        print('[exists] 操作日志已存在')


def main():
    print('===== 开始初始化数据 =====')
    create_users()
    room_types = create_room_types()
    create_rooms(room_types)
    create_logs()
    print('===== 初始化完成 =====')
    print(f'用户总数: {User.objects.count()}')
    print(f'房型总数: {RoomType.objects.count()}')
    print(f'客房总数: {Room.objects.count()}')


if __name__ == '__main__':
    main()
