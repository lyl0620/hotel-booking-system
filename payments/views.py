from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from bookings.models import Booking
from operations.views import log_operation
from users.permissions import IsAdminUser
from .models import Payment
from .serializers import PaymentSerializer


def _gen_no(prefix):
    return f"{prefix}{timezone.now().strftime('%Y%m%d%H%M%S%f')}"


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def pay(request):
    """模拟支付：事务内将订单标记已支付并创建成功支付记录"""
    booking_id = request.data.get('booking_id')
    method = request.data.get('method', '模拟支付')
    if not booking_id:
        return Response({'detail': '缺少 booking_id'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        with transaction.atomic():
            booking = Booking.objects.select_for_update().get(pk=booking_id)
            if booking.user_id != request.user.id and not request.user.is_admin:
                return Response({'detail': '无权支付该订单'}, status=status.HTTP_403_FORBIDDEN)
            if booking.status != 'pending':
                return Response({'detail': f'仅待支付订单可支付（当前：{booking.get_status_display()}）'}, status=status.HTTP_400_BAD_REQUEST)
            now = timezone.now()
            payment = Payment.objects.create(
                payment_no=_gen_no('PAY'), booking=booking, user=booking.user,
                amount=booking.total_amount, method=method, status='success',
                transaction_id=_gen_no('TXN'), paid_at=now,
            )
            booking.status = 'paid'
            booking.save(update_fields=['status', 'updated_at'])
    except Booking.DoesNotExist:
        return Response({'detail': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response({'message': '支付成功', 'payment': PaymentSerializer(payment).data}, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_payments(request):
    """支付记录列表（管理员）"""
    payments = Payment.objects.select_related('booking', 'user').all()
    status_f = request.query_params.get('status')
    if status_f:
        payments = payments.filter(status=status_f)
    payments = payments.order_by('-created_at')
    return Response(PaymentSerializer(payments, many=True).data)
