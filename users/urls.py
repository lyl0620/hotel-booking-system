from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView

from . import views

urlpatterns = [
    # 认证
    path('auth/register/', views.register, name='register'),
    path('auth/login/', views.login, name='login'),
    # JWT 刷新：前端 main.js 的 tryRefresh() 依赖此端点
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/verify/', TokenVerifyView.as_view(), name='token_verify'),
    # 个人资料
    path('my/profile/', views.my_profile, name='my_profile'),
    # 管理员：用户管理
    path('admin/users/', views.admin_users, name='admin_users'),
    path('admin/users/<int:pk>/', views.admin_user_detail, name='admin_user_detail'),
]
