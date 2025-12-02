from django.contrib import admin
from .models import Order, GridStrategy


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['order_id', 'transaction_type', 'tradingsymbol', 'quantity', 'price', 'status', 'created_at']
    list_filter = ['transaction_type', 'status', 'created_at']
    search_fields = ['order_id', 'tradingsymbol']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(GridStrategy)
class GridStrategyAdmin(admin.ModelAdmin):
    list_display = ['symbol', 'grid_gap', 'grid_levels', 'quantity', 'mode', 'status', 'created_at']
    list_filter = ['mode', 'status', 'created_at']
    search_fields = ['symbol']
    readonly_fields = ['created_at']
