from rest_framework import serializers

from payments.models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    """支付记录序列化器"""
    booking_no = serializers.CharField(source='booking.booking_no', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Payment
        fields = ['id', 'payment_no', 'booking', 'booking_no', 'user', 'user_name', 'amount', 'method',
                  'status', 'status_display', 'transaction_id', 'paid_at', 'refunded_at', 'created_at', 'updated_at']
        read_only_fields = ['id', 'payment_no', 'booking', 'user', 'created_at', 'updated_at']
