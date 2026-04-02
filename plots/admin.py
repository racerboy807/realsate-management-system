from django.contrib import admin
from django import forms
from django.shortcuts import redirect
from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from .models import (Project, Plot, Tower, ApartmentUnit, Booking, BookingPayment,
                     PaymentReminder, AgentCommission, SiteVisitRequest, PlotEnquiry)
from django.utils.html import format_html
from django.urls import reverse
from django.contrib import messages


class PlotAdminForm(forms.ModelForm):
    area_cent = forms.DecimalField(
        label='Area (Cent)', max_digits=10, decimal_places=2,
        help_text='Enter area in cents (1 cent = 48.4 sq.yards)'
    )
    price_per_cent = forms.DecimalField(
        label='Price per Cent (₹)', max_digits=12, decimal_places=2,
        help_text='Enter price per cent'
    )

    class Meta:
        model = Plot
        fields = '__all__'
        exclude = ('area', 'price_per_sqyard')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['area_cent'].initial = round(float(self.instance.area) / 48.4, 2)
            self.fields['price_per_cent'].initial = round(float(self.instance.price_per_sqyard) * 48.4, 2)

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.area = round(float(self.cleaned_data['area_cent']) * 48.4, 2)
        instance.price_per_sqyard = round(float(self.cleaned_data['price_per_cent']) / 48.4, 2)
        if commit:
            instance.save()
        return instance


@admin.register(Plot)
class PlotAdmin(admin.ModelAdmin):
    form = PlotAdminForm
    list_display = ('plot_number', 'project', 'area_cent', 'price_per_cent', 'facing', 'status', 'edit_link')
    list_filter = ('project', 'status', 'facing')
    search_fields = ('plot_number', 'project__name')
    list_editable = ('status',)
    ordering = ('project', 'plot_number')
    list_select_related = ('project',)
    show_full_result_count = False
    fieldsets = (
        ('Basic Info', {'fields': ('project', 'plot_number', 'status', 'category')}),
        ('Measurements & Pricing', {'fields': ('area_cent', 'price_per_cent', 'dimensions', 'facing', 'road_width', 'floor')}),
        ('Description', {'fields': ('description',)}),
        ('Map Position', {'fields': ('map_x', 'map_y', 'map_width', 'map_height', 'map_shape'), 'classes': ('collapse',)}),
    )
    actions = ['mark_available', 'mark_sold', 'mark_reserved']

    def edit_link(self, obj):
        url = reverse('admin:plots_plot_change', args=[obj.pk])
        return format_html('<a href="{}" style="background:#0a6cff;color:#fff;padding:4px 12px;border-radius:5px;font-size:0.75rem;font-weight:700;text-decoration:none;">✏ Edit</a>', url)
    edit_link.short_description = 'Edit'

    def mark_available(self, request, queryset):
        queryset.update(status='available')
    mark_available.short_description = "Mark selected as Available"

    def mark_sold(self, request, queryset):
        queryset.update(status='sold')
    mark_sold.short_description = "Mark selected as Sold"

    def mark_reserved(self, request, queryset):
        queryset.update(status='reserved')
    mark_reserved.short_description = "Mark selected as Reserved"

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        # Clean stale log entries automatically
        try:
            ct = ContentType.objects.get_for_model(Plot)
            existing_ids = set(Plot.objects.values_list('id', flat=True))
            LogEntry.objects.filter(content_type=ct).exclude(
                object_id__in=[str(i) for i in existing_ids]
            ).delete()
        except Exception:
            pass
        project_id = request.GET.get('project__id__exact')
        if not project_id and not request.GET:
            first_project = Project.objects.first()
            if first_project:
                return qs.filter(project=first_project).order_by('plot_number')
        return qs.order_by('project__name', 'plot_number')

    def get_deleted_objects(self, objs, request):
        return super().get_deleted_objects(objs, request)

    def history_view(self, request, object_id, extra_context=None):
        try:
            return super().history_view(request, object_id, extra_context)
        except Exception:
            messages.warning(request, 'History not available.')
            return redirect('admin:plots_plot_changelist')


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'project_type', 'location', 'status')
    list_filter = ('project_type', 'status')
    fieldsets = (
        ('Basic Info', {
            'fields': ('name', 'project_type', 'status', 'location', 'state', 'city')
        }),
        ('Details', {
            'fields': ('description', 'map_image')
        }),
    )


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('booking_number', 'customer', 'agreed_price', 'status')
    list_filter = ('status',)
    search_fields = ('booking_number',)


@admin.register(BookingPayment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('booking', 'payment_type', 'amount', 'payment_mode')


@admin.register(SiteVisitRequest)
class SiteVisitAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'project', 'visit_date', 'status')
    list_filter = ('status',)
    list_editable = ('status',)


@admin.register(AgentCommission)
class CommissionAdmin(admin.ModelAdmin):
    list_display = ('booking', 'agent', 'commission_amount', 'status')
    list_editable = ('status',)


admin.site.register(Tower)
admin.site.register(ApartmentUnit)
admin.site.register(PaymentReminder)
admin.site.register(PlotEnquiry)

admin.site.site_header = "Muabra City Developers"
admin.site.site_title  = "Muabra City Developers"
admin.site.index_title = "Real Estate Management"
from django.contrib.admin import AdminSite
_orig = AdminSite.index

def _clean_index(self, request, extra_context=None):
    try:
        from django.contrib.admin.models import LogEntry
        from django.contrib.contenttypes.models import ContentType
        from plots.models import Plot
        ct = ContentType.objects.get_for_model(Plot)
        existing = set(str(i) for i in Plot.objects.values_list('id', flat=True))
        LogEntry.objects.filter(content_type=ct).exclude(object_id__in=existing).delete()
    except Exception:
        pass
    return _orig(self, request, extra_context)

AdminSite.index = _clean_index
