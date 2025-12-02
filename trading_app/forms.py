"""Forms for strategy creation"""
from django import forms
from .models import GridStrategy


class GridStrategyForm(forms.ModelForm):
    expiry_date = forms.ChoiceField(choices=[], required=False, widget=forms.Select(attrs={'class': 'form-control'}))

    class Meta:
        model = GridStrategy
        fields = ['symbol', 'strike', 'grid_gap', 'grid_levels', 'grid_multiplier', 'quantity', 'mode']
        widgets = {
            'symbol': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Start typing to search...'}),
            'strike': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '25200'}),
            'grid_gap': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '50'}),
            'grid_levels': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '3'}),
            'grid_multiplier': forms.NumberInput(attrs={'class': 'form-control', 'value': '1.0', 'step': '0.1'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Number of Lots (e.g. 1)'}),
            'mode': forms.Select(attrs={'class': 'form-control'}),
        }
        labels = {
            'quantity': 'Quantity (Lots)',
            'grid_levels': 'Grid Levels'
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        try:
            from instruments import InstrumentsManager
            manager = InstrumentsManager()
            expiries = manager.get_upcoming_expiries()
            self.fields['expiry_date'].choices = [(e, e) for e in expiries]
        except Exception:
            self.fields['expiry_date'].choices = []
