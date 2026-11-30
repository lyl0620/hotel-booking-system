"""
URL configuration for hotel_manage project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    # Django 内置 admin（与本项目自定义管理后台区分，避免 /admin/ 前缀抢占自定义页面路由）
    path('django-admin/', admin.site.urls),
    # API 路由汇总
    path('api/', include('users.urls')),
    path('api/', include('rooms.urls')),
    path('api/', include('bookings.urls')),
    path('api/', include('payments.urls')),
    path('api/', include('operations.urls')),
    # ===== 前端页面路由 =====
    # 用户端
    path('', views.page_index, name='page_index'),
    path('login/', views.page_login, name='page_login'),
    path('register/', views.page_register, name='page_register'),
    path('rooms/', views.page_rooms, name='page_rooms'),
    path('booking/', views.page_booking, name='page_booking'),
    path('my-orders/', views.page_my_orders, name='page_my_orders'),
    path('profile/', views.page_profile, name='page_profile'),
    # 管理员端
    path('admin/login/', views.page_admin_login, name='page_admin_login'),
    path('admin/dashboard/', views.page_admin_dashboard, name='page_admin_dashboard'),
    path('admin/rooms/', views.page_admin_rooms, name='page_admin_rooms'),
    path('admin/bookings/', views.page_admin_bookings, name='page_admin_bookings'),
    path('admin/users/', views.page_admin_users, name='page_admin_users'),
    path('admin/payments/', views.page_admin_payments, name='page_admin_payments'),
    path('admin/logs/', views.page_admin_logs, name='page_admin_logs'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
