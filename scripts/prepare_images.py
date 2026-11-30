"""把生成的酒店图片裁掉右下角水印、压缩后落到 media / static 目录。

用法：python scripts/prepare_images.py
依赖：Pillow
"""
import os

from PIL import Image

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, 'generated-images')
ROOM_TYPE_DIR = os.path.join(BASE_DIR, 'media', 'room_types')
ROOM_IMAGE_DIR = os.path.join(BASE_DIR, 'media', 'room_images')
STATIC_IMG_DIR = os.path.join(BASE_DIR, 'static', 'img')

# 源文件名前缀 -> (目标文件名, 目标目录, 目标宽度, 水印裁切高度)
# 生成结果的文件名带时间戳后缀，这里按前缀匹配
PLAN = [
    ('Professional_architectural_pho', 'hero.jpg', STATIC_IMG_DIR, 1600, 64),
    ('Wide_interior_photo_of_a_luxur', 'lobby.jpg', STATIC_IMG_DIR, 1200, 64),
    ('Luxury_hotel_rooftop_infinity', 'pool.jpg', STATIC_IMG_DIR, 1200, 64),
    ('Elegant_hotel_all_day_dining_r', 'restaurant.jpg', STATIC_IMG_DIR, 1200, 64),

    ('Interior_photo_of_a_cozy_compa', 'single-1.jpg', ROOM_TYPE_DIR, 1200, 64),
    ('Interior_photo_of_a_bright_mod', 'single-2.jpg', ROOM_TYPE_DIR, 1200, 64),
    ('Interior_photo_of_a_spacious_t', 'standard-1.jpg', ROOM_TYPE_DIR, 1200, 64),
    ('Interior_photo_of_a_twin_bed_s', 'standard-2.jpg', ROOM_TYPE_DIR, 1200, 64),
    ('Interior_photo_of_a_luxury_hot', 'deluxe-1.jpg', ROOM_TYPE_DIR, 1200, 64),
    ('Interior_photo_of_a_deluxe_hot', 'deluxe-2.jpg', ROOM_TYPE_DIR, 1200, 64),
]


def process(src_path, out_path, target_w, crop_bottom):
    img = Image.open(src_path).convert('RGB')
    w, h = img.size
    # 裁掉底部水印条
    img = img.crop((0, 0, w, h - crop_bottom))
    # 等比缩放到目标宽度
    if img.width > target_w:
        ratio = target_w / img.width
        img = img.resize((target_w, int(img.height * ratio)), Image.LANCZOS)
    img.save(out_path, 'JPEG', quality=86, optimize=True, progressive=True)
    return img.size, os.path.getsize(out_path)


def main():
    for d in (ROOM_TYPE_DIR, ROOM_IMAGE_DIR, STATIC_IMG_DIR):
        os.makedirs(d, exist_ok=True)

    sources = os.listdir(SRC_DIR)
    made = []
    for prefix, filename, out_dir, width, crop in PLAN:
        match = next((s for s in sources if s.startswith(prefix)), None)
        if not match:
            print(f'[skip] 未找到源图：{prefix}')
            continue
        out_path = os.path.join(out_dir, filename)
        size, nbytes = process(os.path.join(SRC_DIR, match), out_path, width, crop)
        made.append(out_path)
        rel = os.path.relpath(out_path, BASE_DIR)
        print(f'[ok] {rel}  {size[0]}x{size[1]}  {nbytes / 1024:.0f} KB')

    # 客房照片复用房型图（按房型给每间房一份）
    for name in ('single-1.jpg', 'single-2.jpg', 'standard-1.jpg', 'standard-2.jpg',
                 'deluxe-1.jpg', 'deluxe-2.jpg'):
        src = os.path.join(ROOM_TYPE_DIR, name)
        dst = os.path.join(ROOM_IMAGE_DIR, name)
        if os.path.exists(src):
            with open(src, 'rb') as f:
                data = f.read()
            with open(dst, 'wb') as f:
                f.write(data)
            print(f'[ok] media/room_images/{name}')

    print(f'\n共处理 {len(made)} 张')


if __name__ == '__main__':
    main()
