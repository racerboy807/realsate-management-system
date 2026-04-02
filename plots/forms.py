from django import forms
from .models import Plot, Booking, PlotEnquiry
from accounts.models import CustomUser


class PlotEnquiryForm(forms.ModelForm):
    class Meta:
        model = PlotEnquiry
        fields = ['name', 'phone', 'email', 'message']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your Name'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone Number'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email (optional)'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Your message...'}),
        }


class PlotForm(forms.ModelForm):
    class Meta:
        model = Plot
        fields = [
            'plot_number', 'category', 'status', 'area', 'price_per_sqyard',
            'facing', 'dimensions', 'road_width', 'floor', 'description',
            'map_x', 'map_y', 'map_width', 'map_height', 'map_shape'
        ]
        widgets = {field: forms.TextInput(attrs={'class': 'form-control'}) for field in [
            'plot_number', 'area', 'price_per_sqyard', 'dimensions',
            'road_width', 'floor', 'map_x', 'map_y', 'map_width', 'map_height'
        ]}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields:
            if not hasattr(self.fields[field].widget, 'attrs'):
                continue
            self.fields[field].widget.attrs['class'] = 'form-control'


class BookingForm(forms.ModelForm):
    customer = forms.ModelChoiceField(
        queryset=CustomUser.objects.filter(role='user'),
        widget=forms.Select(attrs={'class': 'form-control'})
    )

    class Meta:
        model = Booking
        fields = ['customer', 'status', 'token_amount', 'amount_paid', 'agreement_date', 'notes']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-control'}),
            'token_amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'amount_paid': forms.NumberInput(attrs={'class': 'form-control'}),
            'agreement_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
