from rest_framework import serializers

from bookings.models import Booking, BookingDetail, CheckIn


class BookingDetailSerializer(serializers.ModelSerializer):
    """订单明细序列化器"""
    room_no = serializers.CharField(source='room.room_no', read_only=True)
    room_type_name = serializers.CharField(source='room_type.name', read_only=True)

    class Meta:
        model = BookingDetail
        fields = ['id', 'room', 'room_no', 'room_type', 'room_type_name', 'unit_price', 'nights', 'subtotal']


class BookingSerializer(serializers.ModelSerializer):
    """订单序列化器（含明细）"""
    details = BookingDetailSerializer(many=True, read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)
    room_no = serializers.CharField(source='room.room_no', read_only=True)
    room_type_name = serializers.CharField(source='room_type.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Booking
        fields = ['id', 'booking_no', 'user', 'user_name', 'room', 'room_no', 'room_type', 'room_type_name',
                  'check_in_date', 'check_out_date', 'nights', 'total_amount', 'contact_phone', 'guests',
                  'remark', 'status', 'status_display',
                  'created_at', 'updated_at', 'details']
        read_only_fields = ['id', 'booking_no', 'user', 'created_at', 'updated_at', 'status']


class CheckInSerializer(serializers.ModelSerializer):
    """入住记录序列化器"""
    booking_no = serializers.CharField(source='booking.booking_no', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)
    room_no = serializers.CharField(source='room.room_no', read_only=True)
    operator_name = serializers.CharField(source='operator.username', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = CheckIn
        fields = ['id', 'booking', 'booking_no', 'user', 'user_name', 'room', 'room_no',
                  'check_in_time', 'check_out_time', 'actual_nights', 'actual_amount',
                  'operator', 'operator_name', 'status', 'status_display', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']
