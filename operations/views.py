from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.permissions import IsAdminUser
from .models import OperationLog
from .serializers import OperationLogSerializer


def log_operation(user, action, target='', detail='', ip=None):
    """记录操作日志（供各管理接口调用）"""
    try:
        OperationLog.objects.create(
            user=user, action=action, target=target, detail=detail, ip=ip or _client_ip(user)
        )
    except Exception:
        pass


def _client_ip(user):
    """无 request 时的兜底 IP"""
    return None


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_logs(request):
    """操作日志列表（管理员）"""
    logs = OperationLog.objects.select_related('user').all()
    action = request.query_params.get('action')
    if action:
        logs = logs.filter(action=action)
    logs = logs[:200]
    return Response(OperationLogSerializer(logs, many=True, context={'request': request}).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def admin_logs_clear(request):
    """清空操作日志（管理员，谨慎使用）"""
    count, _ = OperationLog.objects.all().delete()
    return Response({'message': f'已清空 {count} 条日志'}, status=status.HTTP_200_OK)
