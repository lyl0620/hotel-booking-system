from datetime import datetime
import re

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from operations.views import log_operation
from payments.models import Payment
from rooms.models import Room
from users.permissions import IsAdminUser
from .models import Booking, BookingDetail, CheckIn
from .serializers import BookingSerializer, CheckInSerializer


def _parse_date(value):
    return datetime.strptime(value, '%Y-%m-%d').date()


def _gen_no(prefix):
    return f"{prefix}{timezone.now().strftime('%Y%m%d%H%M%S%f')}"


# ==================== 用户端 ====================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_booking(request):
    """创建预订：事务保证日期冲突检查 + 自动计价 + 生成订单号 + 明细"""
    room_id = request.data.get('room_id')
    check_in = request.data.get('check_in_date')
    check_out = request.data.get('check_out_date')
    contact_phone = (request.data.get('contact_phone') or '').strip()
    remark = (request.data.get('remark') or '').strip()
    raw_guests = request.data.get('guests', 1)
    if raw_guests in (None, ''):
        raw_guests = 1
    try:
        guests = int(raw_guests)
    except (TypeError, ValueError):
        return Response({'detail': '入住人数必须是整数'}, status=status.HTTP_400_BAD_REQUEST)
    if guests < 1:
        return Response({'detail': '入住人数至少 1 人'}, status=status.HTTP_400_BAD_REQUEST)
    if contact_phone and not re.fullmatch(r'[0-9\-+ ]{6,20}', contact_phone):
        return Response({'detail': '联系电话格式不正确'}, status=status.HTTP_400_BAD_REQUEST)
    if len(remark) > 255:
        return Response({'detail': '备注不能超过 255 字'}, status=status.HTTP_400_BAD_REQUEST)
    if not room_id or not check_in or not check_out:
        return Response({'detail': '缺少 room_id / check_in_date / check_out_date'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        room = Room.objects.select_related('room_type').get(pk=room_id)
    except Room.DoesNotExist:
        return Response({'detail': '客房不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        d_in = _parse_date(check_in)
        d_out = _parse_date(check_out)
    except ValueError:
        return Response({'detail': '日期格式应为 YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
    if d_in >= d_out:
        return Response({'detail': '退房日期必须晚于入住日期'}, status=status.HTTP_400_BAD_REQUEST)
    if d_in < timezone.localdate():
        return Response({'detail': '入住日期不能早于今天'}, status=status.HTTP_400_BAD_REQUEST)
    if room.status != 'available':
        return Response({'detail': f'客房 {room.room_no} 当前状态不可预订（{room.get_status_display()}）'}, status=status.HTTP_400_BAD_REQUEST)
    if room.room_type.max_people and guests > room.room_type.max_people:
        return Response({'detail': f'该房型最多入住 {room.room_type.max_people} 人'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            room = Room.objects.select_for_update().select_related('room_type').get(pk=room_id)
            if room.status != 'available':
                return Response({'detail': f'客房 {room.room_no} 已被占用或不可预订'}, status=status.HTTP_400_BAD_REQUEST)
            if Booking.objects.filter(room=room, status__in=('pending', 'paid', 'checked_in'),
                                      check_in_date__lt=d_out, check_out_date__gt=d_in).exists():
                return Response({'detail': f'客房 {room.room_no} 在所选日期已被预订'}, status=status.HTTP_400_BAD_REQUEST)

            nights = (d_out - d_in).days
            unit_price = room.room_type.price_per_night
            total_amount = unit_price * nights
            booking = Booking.objects.create(
                booking_no=_gen_no('BK'), user=request.user, room=room, room_type=room.room_type,
                check_in_date=d_in, check_out_date=d_out, nights=nights,
                total_amount=total_amount, status='pending',
                contact_phone=contact_phone, guests=guests, remark=remark,
            )
            BookingDetail.objects.create(
                booking=booking, room=room, room_type=room.room_type,
                unit_price=unit_price, nights=nights, subtotal=total_amount,
            )
    except Room.DoesNotExist:
        return Response({'detail': '客房不存在'}, status=status.HTTP_404_NOT_FOUND)

    return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_bookings(request):
    """我的订单列表"""
    bookings = Booking.objects.select_related('user', 'room', 'room_type').filter(user=request.user)
    status_f = request.query_params.get('status')
    if status_f:
        bookings = bookings.filter(status=status_f)
    bookings = bookings.order_by('-created_at')
    return Response(BookingSerializer(bookings, many=True).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_booking_detail(request, pk):
    """我的订单详情（含明细，仅本人）"""
    try:
        booking = Booking.objects.select_related('user', 'room', 'room_type').prefetch_related('details').get(pk=pk, user=request.user)
    except Booking.DoesNotExist:
        return Response({'detail': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(BookingSerializer(booking).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def cancel_booking(request, pk):
    """取消订单：待支付直接取消；已支付自动退款（事务）"""
    try:
        with transaction.atomic():
            booking = Booking.objects.select_for_update().get(pk=pk, user=request.user)
            if booking.status == 'pending':
                booking.status = 'cancelled'
                booking.save(update_fields=['status', 'updated_at'])
                return Response({'message': '订单已取消', 'booking': BookingSerializer(booking).data})
            if booking.status == 'paid':
                Payment.objects.filter(booking=booking, status='success').update(
                    status='refunded', refunded_at=timezone.now())
                booking.status = 'cancelled'
                booking.save(update_fields=['status', 'updated_at'])
                log_operation(request.user, 'refund', 'Booking', f"取消订单 {booking.booking_no} 并自动退款")
                return Response({'message': '订单已取消，支付记录已自动退款', 'booking': BookingSerializer(booking).data})
            return Response({'detail': f'当前状态（{booking.get_status_display()}）不可取消'}, status=status.HTTP_400_BAD_REQUEST)
    except Booking.DoesNotExist:
        return Response({'detail': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)


# ==================== 管理员端 ====================

@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_bookings(request):
    """订单列表（按状态/日期筛选）"""
    bookings = Booking.objects.select_related('user', 'room', 'room_type').all()
    status_f = request.query_params.get('status')
    if status_f:
        bookings = bookings.filter(status=status_f)
    date_from = request.query_params.get('date_from')
    date_to = request.query_params.get('date_to')
    if date_from:
        bookings = bookings.filter(created_at__date__gte=_parse_date(date_from))
    if date_to:
        bookings = bookings.filter(created_at__date__lte=_parse_date(date_to))
    bookings = bookings.order_by('-created_at')
    return Response(BookingSerializer(bookings, many=True).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_booking_detail(request, pk):
    """订单详情（含明细）"""
    try:
        booking = Booking.objects.select_related('user', 'room', 'room_type').prefetch_related('details').get(pk=pk)
    except Booking.DoesNotExist:
        return Response({'detail': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(BookingSerializer(booking).data)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_check_ins(request):
    """入住记录列表(GET) / 入住登记(POST，将已支付订单转为已入住并创建入住记录)"""
    if request.method == 'GET':
        checkins = CheckIn.objects.select_related('booking', 'user', 'room', 'operator').all().order_by('-created_at')
        return Response(CheckInSerializer(checkins, many=True).data)

    booking_id = request.data.get('booking_id')
    if not booking_id:
        return Response({'detail': '缺少 booking_id'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        with transaction.atomic():
            booking = Booking.objects.select_for_update().select_related('user', 'room').get(pk=booking_id)
            if booking.status != 'paid':
                return Response({'detail': f'仅已支付订单可办理入住（当前：{booking.get_status_display()}）'}, status=status.HTTP_400_BAD_REQUEST)
            if CheckIn.objects.filter(booking=booking, status='checked_in').exists():
                return Response({'detail': '该订单已办理入住'}, status=status.HTTP_400_BAD_REQUEST)
            now = timezone.now()
            checkin = CheckIn.objects.create(
                booking=booking, user=booking.user, room=booking.room,
                check_in_time=now, actual_nights=booking.nights, actual_amount=booking.total_amount,
                operator=request.user, status='checked_in',
            )
            booking.status = 'checked_in'
            booking.save(update_fields=['status', 'updated_at'])
    except Booking.DoesNotExist:
        return Response({'detail': '订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    log_operation(request.user, 'check_in', 'CheckIn', f"入住登记: 订单 {booking.booking_no} 客房 {booking.room.room_no}")
    return Response(CheckInSerializer(checkin).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_checkout(request, pk):
    """退房管理：计算实际金额，订单=已完成"""
    try:
        with transaction.atomic():
            checkin = CheckIn.objects.select_for_update().select_related('booking', 'booking__room', 'booking__room_type', 'user', 'room').get(pk=pk)
            booking = checkin.booking
            if booking.status != 'checked_in':
                return Response({'detail': f'订单当前状态（{booking.get_status_display()}）不可退房'}, status=status.HTTP_400_BAD_REQUEST)
            if checkin.status != 'checked_in':
                return Response({'detail': '该入住记录已完成退房'}, status=status.HTTP_400_BAD_REQUEST)

            now = timezone.now()
            # 实际晚数：从入住到退房的天数（至少 1 晚）
            actual_nights = max(1, (now.date() - checkin.check_in_time.date()).days) if checkin.check_in_time else booking.nights
            unit_price = booking.room_type.price_per_night
            actual_amount = unit_price * actual_nights

            checkin.check_out_time = now
            checkin.actual_nights = actual_nights
            checkin.actual_amount = actual_amount
            checkin.status = 'checked_out'
            checkin.save(update_fields=['check_out_time', 'actual_nights', 'actual_amount', 'status', 'updated_at'])

            booking.status = 'completed'
            booking.nights = actual_nights
            booking.total_amount = actual_amount
            booking.save(update_fields=['status', 'nights', 'total_amount', 'updated_at'])
    except CheckIn.DoesNotExist:
        return Response({'detail': '入住记录不存在'}, status=status.HTTP_404_NOT_FOUND)
    log_operation(request.user, 'checkout', 'CheckIn', f"退房结算: 订单 {booking.booking_no} 实际金额 {actual_amount}")
    return Response({'message': '退房成功', 'check_in': CheckInSerializer(checkin).data})


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_dashboard_stats(request):
    """统计仪表盘：营业额、订单量、入住率、房型统计"""
    bookings = Booking.objects.all()
    revenue = bookings.filter(status__in=['paid', 'checked_in', 'completed']).aggregate(total=Sum('total_amount'))['total'] or 0
    orders_total = bookings.count()
    status_counts = {s: bookings.filter(status=s).count() for s, _ in Booking.STATUS_CHOICES}

    rooms_total = Room.objects.count()
    occupied_rooms = CheckIn.objects.filter(status='checked_in').values('room_id').distinct().count()
    occupancy_rate = round(occupied_rooms / rooms_total * 100, 2) if rooms_total else 0

    room_type_stats = []
    # 房型统计：房间数 + 订单数 + 营收
    from rooms.models import RoomType
    for rt in RoomType.objects.all():
        room_count = rt.rooms.count()
        order_count = Booking.objects.filter(room_type=rt).count()
        rt_revenue = Booking.objects.filter(room_type=rt, status__in=['paid', 'checked_in', 'completed']).aggregate(total=Sum('total_amount'))['total'] or 0
        room_type_stats.append({
            'room_type_id': rt.id, 'name': rt.name, 'room_count': room_count,
            'order_count': order_count, 'revenue': float(rt_revenue),
        })

    recent_orders = BookingSerializer(
        Booking.objects.select_related('user', 'room', 'room_type').order_by('-created_at')[:5], many=True).data

    return Response({
        'total_revenue': float(revenue),
        'total_orders': orders_total,
        'status_counts': status_counts,
        'occupied_rooms': occupied_rooms,
        'rooms_total': rooms_total,
        'occupancy_rate': occupancy_rate,
        'room_type_stats': room_type_stats,
        'recent_orders': recent_orders,
    })
