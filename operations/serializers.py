from rest_framework import serializers

from operations.models import OperationLog


class OperationLogSerializer(serializers.ModelSerializer):
    """操作日志序列化器"""
    user_name = serializers.CharField(source='user.username', read_only=True, default=None)

    class Meta:
        model = OperationLog
        fields = ['id', 'user', 'user_name', 'action', 'target', 'detail', 'ip', 'created_at']
        read_only_fields = ['created_at']
