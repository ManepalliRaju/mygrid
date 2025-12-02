"""URL configuration for trading_app"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('strategy/create/', views.strategy_create, name='strategy_create'),
    path('strategy/<int:pk>/', views.strategy_detail, name='strategy_detail'),
    path('strategy/<int:pk>/start/', views.strategy_start, name='strategy_start'),
    path('strategy/<int:pk>/stop/', views.strategy_stop, name='strategy_stop'),
    path('strategy/<int:pk>/resume/', views.strategy_resume, name='strategy_resume'),
    path('strategy/<int:pk>/delete/', views.strategy_delete, name='strategy_delete'),
    path('global/reset/', views.global_reset, name='global_reset'),
    path('monitor/<int:pk>/', views.monitor, name='monitor'),
    path('orders/', views.orders_list, name='orders_list'),
    path('orders/strategy/<int:pk>/', views.strategy_orders, name='strategy_orders'),
    path('api/orders/', views.api_orders_update, name='api_orders'),
    path('api/symbol-search/', views.symbol_search, name='symbol_search'),
    path('api/strategy-updates/', views.api_strategy_updates, name='api_strategy_updates'),
]
