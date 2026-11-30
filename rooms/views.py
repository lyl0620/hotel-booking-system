from datetime import datetime

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from bookings.models import Booking
from operations.views import log_operation
from users.permissions import IsAdminUser
from .models import Room, RoomImage, RoomType
from .serializers import RoomImageSerializer, RoomSerializer, RoomTypeSerializer

# 参与预订冲突检查的订单状态
ACTIVE_BOOKING_STATUS = ('pending', 'paid', 'checked_in')


def _parse_date(value):
    return datetime.strptime(value, '%Y-%m-%d').date()


def _overlap(room, check_in, check_out, exclude_booking=None):
    """房间在 [check_in, check_out) 是否与有效订单日期冲突"""
    qs = Booking.objects.filter(room=room, status__in=ACTIVE_BOOKING_STATUS)
    if exclude_booking:
        qs = qs.exclude(pk=exclude_booking.pk)
    return qs.filter(check_in_date__lt=check_out, check_out_date__gt=check_in).exists()


# ==================== 用户端 ====================

@api_view(['GET'])
@permission_classes([AllowAny])
def room_list(request):
    """客房列表：支持房型、价格区间、入住日期筛选"""
    rooms = Room.objects.select_related('room_type').prefetch_related('images').all()

    room_type = request.query_params.get('room_type')
    if room_type:
        rooms = rooms.filter(room_type_id=int(room_type)) if room_type.isdigit() else rooms.filter(room_type__name=room_type)
    min_price = request.query_params.get('min_price')
    max_price = request.query_params.get('max_price')
    if min_price:
        rooms = rooms.filter(room_type__price_per_night__gte=min_price)
    if max_price:
        rooms = rooms.filter(room_type__price_per_night__lte=max_price)

    check_in = request.query_params.get('check_in_date')
    check_out = request.query_params.get('check_out_date')
    if check_in and check_out:
        try:
            d_in = _parse_date(check_in)
            d_out = _parse_date(check_out)
        except ValueError:
            return Response({'detail': '日期格式应为 YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
        available_ids = [r.id for r in rooms if r.status == 'available' and not _overlap(r, d_in, d_out)]
        rooms = rooms.filter(id__in=available_ids)

    return Response(RoomSerializer(rooms, many=True, context={'request': request}).data)


@api_view(['GET'])
@permission_classes([AllowAny])
def room_available(request):
    """查询指定日期空闲客房"""
    check_in = request.query_params.get('check_in_date')
    check_out = request.query_params.get('check_out_date')
    if not check_in or not check_out:
        return Response({'detail': '缺少 check_in_date / check_out_date 参数'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        d_in = _parse_date(check_in)
        d_out = _parse_date(check_out)
    except ValueError:
        return Response({'detail': '日期格式应为 YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
    if d_in >= d_out:
        return Response({'detail': '退房日期必须晚于入住日期'}, status=status.HTTP_400_BAD_REQUEST)

    rooms = Room.objects.select_related('room_type').prefetch_related('images').filter(status='available')
    result = [room for room in rooms if not _overlap(room, d_in, d_out)]
    return Response(RoomSerializer(result, many=True, context={'request': request}).data)


@api_view(['GET'])
@permission_classes([AllowAny])
def room_detail(request, pk):
    """客房详情（含图片）—— 公开信息，未登录也可查看，便于未登录用户先看房再登录下单"""
    try:
        room = Room.objects.select_related('room_type').prefetch_related('images').get(pk=pk)
    except Room.DoesNotExist:
        return Response({'detail': '客房不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(RoomSerializer(room, context={'request': request}).data)


# ==================== 管理员端 ====================

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_room_types(request):
    """房型列表 / 新建房型"""
    if request.method == 'GET':
        types = RoomType.objects.all()
        return Response(RoomTypeSerializer(types, many=True, context={'request': request}).data)
    serializer = RoomTypeSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    log_operation(request.user, 'create', 'RoomType', f"新建房型: {serializer.data['name']}")
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_room_type_detail(request, pk):
    """修改 / 删除房型"""
    try:
        room_type = RoomType.objects.get(pk=pk)
    except RoomType.DoesNotExist:
        return Response({'detail': '房型不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'PUT':
        serializer = RoomTypeSerializer(room_type, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_operation(request.user, 'update', 'RoomType', f"修改房型: {room_type.name}")
        return Response(serializer.data)
    # DELETE：房型下有客房时禁止删除
    if room_type.rooms.exists():
        return Response({'detail': '该房型下存在客房，无法删除'}, status=status.HTTP_400_BAD_REQUEST)
    log_operation(request.user, 'delete', 'RoomType', f"删除房型: {room_type.name}")
    room_type.delete()
    return Response({'message': '删除成功'}, status=status.HTTP_200_OK)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_rooms(request):
    """客房列表 / 新建客房"""
    if request.method == 'GET':
        rooms = Room.objects.select_related('room_type').prefetch_related('images').all()
        room_type = request.query_params.get('room_type')
        if room_type:
            rooms = rooms.filter(room_type_id=int(room_type)) if room_type.isdigit() else rooms.filter(room_type__name=room_type)
        status_f = request.query_params.get('status')
        if status_f:
            rooms = rooms.filter(status=status_f)
        return Response(RoomSerializer(rooms, many=True, context={'request': request}).data)
    serializer = RoomSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    log_operation(request.user, 'create', 'Room', f"新建客房: {serializer.data['room_no']}")
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_room_detail(request, pk):
    """修改 / 删除客房"""
    try:
        room = Room.objects.get(pk=pk)
    except Room.DoesNotExist:
        return Response({'detail': '客房不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'PUT':
        serializer = RoomSerializer(room, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_operation(request.user, 'update', 'Room', f"修改客房: {room.room_no}")
        return Response(serializer.data)
    if room.bookings.exists():
        return Response({'detail': '该客房存在订单记录，无法删除'}, status=status.HTTP_400_BAD_REQUEST)
    log_operation(request.user, 'delete', 'Room', f"删除客房: {room.room_no}")
    room.delete()
    return Response({'message': '删除成功'}, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_room_images(request, pk):
    """为客房新增图片（可指定 is_primary）"""
    try:
        room = Room.objects.get(pk=pk)
    except Room.DoesNotExist:
        return Response({'detail': '客房不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RoomImageSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    is_primary = serializer.validated_data.get('is_primary', False)
    with transaction.atomic():
        if is_primary:
            RoomImage.objects.filter(room=room, is_primary=True).update(is_primary=False)
        serializer.save(room=room)
    log_operation(request.user, 'create', 'RoomImage', f"客房 {room.room_no} 添加图片")
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_image_delete(request, pk):
    """删除客房图片"""
    try:
        image = RoomImage.objects.get(pk=pk)
    except RoomImage.DoesNotExist:
        return Response({'detail': '图片不存在'}, status=status.HTTP_404_NOT_FOUND)
    room_no = image.room.room_no
    log_operation(request.user, 'delete', 'RoomImage', f"客房 {room_no} 删除图片")
    image.delete()
    return Response({'message': '删除成功'}, status=status.HTTP_200_OK)
