"""
Django models wrapping existing database.py tables
Does NOT modify existing logic
"""
from django.db import models


class Order(models.Model):
    """Wrapper for existing orders table created by database.py"""
    
    order_id = models.AutoField(primary_key=True)
    symbol = models.CharField(max_length=20, null=True, blank=True)
    exchange = models.CharField(max_length=10, null=True, blank=True)
    tradingsymbol = models.CharField(max_length=50, null=True, blank=True)
    transaction_type = models.CharField(max_length=10, null=True, blank=True)
    order_type = models.CharField(max_length=20, null=True, blank=True)
    quantity = models.IntegerField(null=True, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    trigger_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    product = models.CharField(max_length=10, null=True, blank=True)
    validity = models.CharField(max_length=10, null=True, blank=True)
    status = models.CharField(max_length=20, default='PENDING')
    tag = models.CharField(max_length=50, null=True, blank=True)
    archived = models.BooleanField(default=False)
    status_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'orders'  # Use existing table
        managed = False  # Don't let Django manage this table
        ordering = ['-created_at']
    
    def __str__(self):
        return f"#{self.order_id} - {self.transaction_type} {self.tradingsymbol}"


class GridStrategy(models.Model):
    """Model to track grid strategies created via web interface"""
    
    symbol = models.CharField(max_length=50)
    expiry = models.DateField(null=True, blank=True)
    strike = models.DecimalField(max_digits=10, decimal_places=2)
    grid_gap = models.DecimalField(max_digits=10, decimal_places=2)
    grid_levels = models.IntegerField()
    grid_multiplier = models.DecimalField(max_digits=5, decimal_places=2, default=1.0)
    quantity = models.IntegerField()
    mode = models.CharField(max_length=10, choices=[('PAPER', 'Paper Trading'), ('REAL', 'Real Trading')], default='PAPER')
    status = models.CharField(max_length=20, default='PENDING')
    ltp = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    grid_base = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    option_type = models.CharField(max_length=10, null=True, blank=True)
    realized_pnl = models.DecimalField(max_digits=15, decimal_places=2, default=0, help_text="Cumulative realized profit/loss")
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.symbol} - Gap:{self.grid_gap} Levels:{self.grid_levels}"
