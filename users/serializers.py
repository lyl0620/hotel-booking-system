from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """用户信息序列化器（注册/登录/资料）"""

    class Meta:
        model = User
        fields = ['id', 'username', 'real_name', 'phone', 'email', 'avatar', 'is_admin', 'is_active', 'created_at']
        read_only_fields = ['id', 'is_admin', 'created_at']


class RegisterSerializer(serializers.ModelSerializer):
    """注册序列化器：密码经 set_password 哈希存储（可被 check_password 验证）"""
    password = serializers.CharField(write_only=True, min_length=6, max_length=128, style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ['username', 'password', 'real_name', 'phone']

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError('用户名已存在')
        return value

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user
