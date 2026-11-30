from django.urls import path

from . import views

urlpatterns = [
    path('payments/pay/', views.pay, name='pay'),
    path('admin/payments/', views.admin_payments, name='admin_payments'),
]
