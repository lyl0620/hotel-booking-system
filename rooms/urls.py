from django.urls import path

from . import views

urlpatterns = [
    # 用户端
    path('rooms/list/', views.room_list, name='room_list'),
    path('rooms/available/', views.room_available, name='room_available'),
    path('rooms/<int:pk>/', views.room_detail, name='room_detail'),
    # 管理员端
    path('admin/room-types/', views.admin_room_types, name='admin_room_types'),
    path('admin/room-types/<int:pk>/', views.admin_room_type_detail, name='admin_room_type_detail'),
    path('admin/rooms/', views.admin_rooms, name='admin_rooms'),
    path('admin/rooms/<int:pk>/', views.admin_room_detail, name='admin_room_detail'),
    path('admin/rooms/<int:pk>/images/', views.admin_room_images, name='admin_room_images'),
    path('admin/images/<int:pk>/', views.admin_image_delete, name='admin_image_delete'),
]
