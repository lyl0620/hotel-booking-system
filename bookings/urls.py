from django.urls import path

from . import views

urlpatterns = [
    # 用户端
    path('bookings/create/', views.create_booking, name='create_booking'),
    path('my/bookings/', views.my_bookings, name='my_bookings'),
    path('my/bookings/<int:pk>/', views.my_booking_detail, name='my_booking_detail'),
    path('my/bookings/<int:pk>/cancel/', views.cancel_booking, name='cancel_booking'),
    # 管理员端
    path('admin/bookings/', views.admin_bookings, name='admin_bookings'),
    path('admin/bookings/<int:pk>/', views.admin_booking_detail, name='admin_booking_detail'),
    path('admin/check-ins/', views.admin_check_ins, name='admin_check_ins'),
    path('admin/check-ins/<int:pk>/checkout/', views.admin_checkout, name='admin_checkout'),
    path('admin/dashboard/stats/', views.admin_dashboard_stats, name='admin_dashboard_stats'),
]
