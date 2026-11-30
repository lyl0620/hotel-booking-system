"""
hotel_manage / 前端页面渲染视图
职责：渲染用户端与管理员端 HTML 页面（前后端分离，数据经 REST API JSON 获取）
"""
from django.shortcuts import render


# ==================== 用户端页面 ====================

def page_index(request):
    return render(request, 'user/index.html')


def page_login(request):
    return render(request, 'user/login.html')


def page_register(request):
    return render(request, 'user/register.html')


def page_rooms(request):
    return render(request, 'user/rooms.html')


def page_booking(request):
    return render(request, 'user/booking.html')


def page_my_orders(request):
    return render(request, 'user/my_orders.html')


def page_profile(request):
    return render(request, 'user/profile.html')


# ==================== 管理员端页面 ====================

def page_admin_login(request):
    return render(request, 'admin/admin_login.html')


def page_admin_dashboard(request):
    return render(request, 'admin/dashboard.html')


def page_admin_rooms(request):
    return render(request, 'admin/admin_rooms.html')


def page_admin_bookings(request):
    return render(request, 'admin/admin_bookings.html')


def page_admin_users(request):
    return render(request, 'admin/admin_users.html')


def page_admin_payments(request):
    return render(request, 'admin/admin_payments.html')


def page_admin_logs(request):
    return render(request, 'admin/admin_logs.html')
