from rest_framework import serializers

from rooms.models import RoomType, Room, RoomImage


class RoomTypeSerializer(serializers.ModelSerializer):
    """房型序列化器"""
    room_count = serializers.IntegerField(source='rooms.count', read_only=True)

    class Meta:
        model = RoomType
        fields = ['id', 'name', 'description', 'price_per_night', 'bed_type', 'area', 'max_people', 'image', 'room_count', 'created_at']
        read_only_fields = ['created_at']


class RoomImageSerializer(serializers.ModelSerializer):
    """客房图片序列化器"""
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = RoomImage
        fields = ['id', 'room', 'image', 'image_url', 'is_primary', 'created_at']
        read_only_fields = ['room', 'created_at']

    def get_image_url(self, obj):
        request = self.context.get('request')
        if obj.image:
            return request.build_absolute_uri(obj.image.url) if request else obj.image.url
        return None


class RoomSerializer(serializers.ModelSerializer):
    """客房序列化器（含房型与图片）"""
    room_type_name = serializers.CharField(source='room_type.name', read_only=True)
    room_type_price = serializers.DecimalField(source='room_type.price_per_night', max_digits=10, decimal_places=2, read_only=True)
    images = RoomImageSerializer(many=True, read_only=True)

    class Meta:
        model = Room
        fields = ['id', 'room_no', 'room_type', 'room_type_name', 'room_type_price', 'floor', 'status', 'remark', 'images', 'created_at']
        read_only_fields = ['created_at']
