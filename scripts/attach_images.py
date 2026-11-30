"""把 media 下的酒店图片关联到房型与客房（幂等，可重复执行）。

用法：python manage.py shell < scripts/attach_images.py
或：  python scripts/attach_images.py（内部自动 setup django）
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hotel_manage.settings')

import django  # noqa: E402

django.setup()

from rooms.models import Room, RoomImage, RoomType  # noqa: E402

# 房型名 -> (主图, 备图)
TYPE_IMAGES = {
    '单人间': ('room_types/single-1.jpg', 'room_types/single-2.jpg'),
    '标准间': ('room_types/standard-1.jpg', 'room_types/standard-2.jpg'),
    '豪华间': ('room_types/deluxe-1.jpg', 'room_types/deluxe-2.jpg'),
}

# 房型名 -> 客房图片（与 room_types 同名文件，已在 room_images 下各存一份）
ROOM_IMAGES = {
    '单人间': ('room_images/single-1.jpg', 'room_images/single-2.jpg'),
    '标准间': ('room_images/standard-1.jpg', 'room_images/standard-2.jpg'),
    '豪华间': ('room_images/deluxe-1.jpg', 'room_images/deluxe-2.jpg'),
}


def main():
    # 1) 房型主图
    for rt in RoomType.objects.all():
        pair = TYPE_IMAGES.get(rt.name)
        if not pair:
            print(f'[skip] 房型 {rt.name} 没有配图规则')
            continue
        rt.image.name = pair[0]
        rt.save(update_fields=['image'])
        print(f'[type] {rt.name} -> {pair[0]}')

    # 2) 客房图片：每间房 2 张（主图 + 备图），按房间序号交替
    updated = 0
    for idx, room in enumerate(Room.objects.select_related('room_type').order_by('id')):
        pair = ROOM_IMAGES.get(room.room_type.name)
        if not pair:
            continue
        first, second = pair if idx % 2 == 0 else (pair[1], pair[0])
        room.images.all().delete()
        RoomImage.objects.create(room=room, image=first, is_primary=True)
        RoomImage.objects.create(room=room, image=second, is_primary=False)
        updated += 1

    print(f'[room] 已为 {updated} 间客房写入图片（每间 2 张）')
    print(f'[stat] RoomImage 总数：{RoomImage.objects.count()}')


if __name__ == '__main__':
    main()
