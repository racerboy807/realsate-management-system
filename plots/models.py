from django.db import models
from django.conf import settings
from django.utils import timezone
import uuid


class Project(models.Model):
    STATUS_CHOICES = (
        ('upcoming', 'Upcoming'),
        ('active', 'Active'),
        ('sold_out', 'Sold Out'),
        ('completed', 'Completed'),
    )
    TYPE_CHOICES = (
        ('plots', 'Plotted Development'),
        ('apartments', 'Apartments'),
        ('villas', 'Villas'),
        ('commercial', 'Commercial'),
        ('industrial', 'Industrial'),
    )
    name            = models.CharField(max_length=200)
    description     = models.TextField(blank=True)
    location        = models.CharField(max_length=300)
    city            = models.CharField(max_length=100, blank=True)
    state           = models.CharField(max_length=100, blank=True)
    project_type    = models.CharField(max_length=20, choices=TYPE_CHOICES, default='plots')
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    total_area = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, default=0)
    launch_date     = models.DateField(null=True, blank=True)
    completion_date = models.DateField(null=True, blank=True)
    # Map
    map_image       = models.ImageField(upload_to='project_maps/', blank=True, null=True)
    map_width       = models.IntegerField(default=1200)
    map_height      = models.IntegerField(default=800)
    # Media
    brochure        = models.FileField(upload_to='brochures/', blank=True, null=True)
    thumbnail       = models.ImageField(upload_to='thumbnails/', blank=True, null=True)
    # Pricing
    base_price      = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text='Base price per sq.yard')
    registration_fee_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text='Registration fee %')
    stamp_duty_pct  = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text='Stamp duty %')
    gst_pct         = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text='GST %')
    created_at      = models.DateTimeField(auto_now_add=True)
    is_active       = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    def get_stats(self):
        plots = self.plots.all()
        return {
            'total': plots.count(),
            'available': plots.filter(status='available').count(),
            'booked': plots.filter(status='booked').count(),
            'sold': plots.filter(status='sold').count(),
            'reserved': plots.filter(status='reserved').count(),
            'blocked': plots.filter(status='blocked').count(),
            'on_hold': plots.filter(status='on_hold').count(),
        }


class ProjectMedia(models.Model):
    TYPE_CHOICES = (('image','Image'),('video','Video'),('floor_plan','Floor Plan'),('master_plan','Master Plan'))
    project    = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='media')
    media_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='image')
    title      = models.CharField(max_length=200, blank=True)
    file       = models.FileField(upload_to='project_media/')
    is_primary = models.BooleanField(default=False)
    order      = models.IntegerField(default=0)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.project.name} – {self.media_type}"


class PlotCategory(models.Model):
    name  = models.CharField(max_length=100)
    color = models.CharField(max_length=7, default='#3498db')

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = 'Plot Categories'


class Plot(models.Model):
    STATUS_CHOICES = (
        ('available','Available'), ('on_hold','On Hold'), ('booked','Booked'),
        ('sold','Sold'), ('reserved','Reserved'), ('blocked','Blocked'),
        ('registered','Registered'),
    )
    FACING_CHOICES = (
        ('north','North'), ('south','South'), ('east','East'), ('west','West'),
        ('north_east','North East'), ('north_west','North West'),
        ('south_east','South East'), ('south_west','South West'),
    )
    project         = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='plots')
    category        = models.ForeignKey(PlotCategory, on_delete=models.SET_NULL, null=True, blank=True)
    plot_number     = models.CharField(max_length=50)
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    area            = models.DecimalField(max_digits=10, decimal_places=2, help_text='Area in sq.yards')
    price_per_sqyard= models.DecimalField(max_digits=12, decimal_places=2, help_text='Price per sq.yard')
    facing          = models.CharField(max_length=20, choices=FACING_CHOICES, blank=True)
    dimensions      = models.CharField(max_length=100, blank=True)
    road_width      = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    floor           = models.IntegerField(null=True, blank=True)
    tower_block     = models.CharField(max_length=50, blank=True, help_text='Tower / Block name for apartments')
    description     = models.TextField(blank=True)
    # Map coords
    map_x           = models.IntegerField(default=0)
    map_y           = models.IntegerField(default=0)
    map_width       = models.IntegerField(default=60)
    map_height      = models.IntegerField(default=50)
    map_shape       = models.TextField(blank=True)
    # Hold/block
    hold_expiry     = models.DateTimeField(null=True, blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('project', 'plot_number')
        ordering = ['plot_number']

    def __str__(self):
        return f"Plot {self.plot_number} – {self.project.name}"

    def get_total_price(self):
        return self.area_cent() * self.price_per_cent()

    def get_status_color(self):
        return {
            'available': '#27ae60', 'on_hold': '#f39c12', 'booked': '#e67e22',
            'sold': '#e74c3c', 'reserved': '#9b59b6', 'blocked': '#95a5a6',
            'registered': '#2980b9',
        }.get(self.status, '#3498db')

    def is_hold_expired(self):
        if self.status == 'on_hold' and self.hold_expiry:
            return timezone.now() > self.hold_expiry
        return False

    def area_cent(self):
        """1 cent = 48.4 sq.yards"""
        return round(float(self.area) / 48.4, 2)
    area_cent.short_description = 'Area (Cent)'

    def price_per_cent(self):
        """Price per cent = price_per_sqyard x 48.4"""
        return round(float(self.price_per_sqyard) * 48.4, 2)
    price_per_cent.short_description = 'Price/Cent (₹)'

    def total_price_cent(self):
        """Total price based on cents"""
        return round(self.area_cent() * self.price_per_cent(), 2)
    total_price_cent.short_description = 'Total Price (₹)'


class InstallmentPlan(models.Model):
    """Reusable payment plan template"""
    project     = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='installment_plans')
    name        = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} – {self.project.name}"


class InstallmentMilestone(models.Model):
    plan        = models.ForeignKey(InstallmentPlan, on_delete=models.CASCADE, related_name='milestones')
    name        = models.CharField(max_length=200, help_text='e.g. Token, On Agreement, Foundation')
    percentage  = models.DecimalField(max_digits=5, decimal_places=2, help_text='% of total price')
    due_days    = models.IntegerField(default=0, help_text='Days from booking date')
    order       = models.IntegerField(default=0)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.plan.name} – {self.name} ({self.percentage}%)"


class Booking(models.Model):
    STATUS_CHOICES = (
        ('enquiry','Enquiry'), ('token','Token Paid'), ('agreement','Agreement Signed'),
        ('payment_pending','Payment Pending'), ('confirmed','Confirmed'),
        ('registered','Registered'), ('cancelled','Cancelled'),
    )
    plot            = models.ForeignKey(Plot, on_delete=models.CASCADE, related_name='bookings')
    customer        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookings')
    agent           = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                        null=True, blank=True, related_name='agent_bookings')
    installment_plan= models.ForeignKey(InstallmentPlan, on_delete=models.SET_NULL, null=True, blank=True)
    status          = models.CharField(max_length=30, choices=STATUS_CHOICES, default='enquiry')
    booking_number  = models.CharField(max_length=20, unique=True, blank=True)
    booking_date    = models.DateTimeField(auto_now_add=True)
    agreement_date  = models.DateField(null=True, blank=True)
    registration_date = models.DateField(null=True, blank=True)
    # Pricing
    agreed_price    = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    token_amount    = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount        = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    other_charges   = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text='Reg fee, stamp duty etc')
    notes           = models.TextField(blank=True)

    def save(self, *args, **kwargs):
        if not self.booking_number:
            self.booking_number = f"BK{uuid.uuid4().hex[:8].upper()}"
        if not self.agreed_price:
            self.agreed_price = self.plot.get_total_price()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.booking_number} – Plot {self.plot.plot_number}"

    def total_payable(self):
        return self.agreed_price + self.other_charges - self.discount

    def total_paid(self):
        return sum(p.amount for p in self.payments.filter(status='confirmed'))

    def balance_due(self):
        return self.total_payable() - self.total_paid()

    def payment_percentage(self):
        tp = self.total_payable()
        if tp == 0: return 0
        return round((self.total_paid() / tp) * 100, 1)


class BookingPayment(models.Model):
    MODE_CHOICES = (
        ('cash','Cash'), ('cheque','Cheque'), ('neft','NEFT/RTGS'),
        ('upi','UPI'), ('dd','Demand Draft'), ('online','Online'),
    )
    STATUS_CHOICES = (('pending','Pending'), ('confirmed','Confirmed'), ('failed','Failed'))
    PAYMENT_TYPE   = (
        ('token','Token'), ('installment','Installment'), ('registration','Registration'),
        ('stamp_duty','Stamp Duty'), ('maintenance','Maintenance'), ('other','Other'),
    )
    booking         = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='payments')
    milestone       = models.ForeignKey(InstallmentMilestone, on_delete=models.SET_NULL, null=True, blank=True)
    payment_type    = models.CharField(max_length=20, choices=PAYMENT_TYPE, default='installment')
    amount          = models.DecimalField(max_digits=12, decimal_places=2)
    payment_mode    = models.CharField(max_length=20, choices=MODE_CHOICES, default='neft')
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    transaction_ref = models.CharField(max_length=200, blank=True)
    payment_date    = models.DateField()
    receipt         = models.FileField(upload_to='payment_receipts/', blank=True, null=True)
    notes           = models.TextField(blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    created_by      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                         null=True, blank=True, related_name='payments_added')

    def __str__(self):
        return f"₹{self.amount} – {self.booking.booking_number}"


class PaymentReminder(models.Model):
    STATUS_CHOICES = (('pending','Pending'), ('sent','Sent'), ('done','Done'))
    booking         = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='reminders')
    title           = models.CharField(max_length=200)
    amount          = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    due_date        = models.DateField()
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes           = models.TextField(blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['due_date']

    def is_overdue(self):
        return self.status == 'pending' and self.due_date < timezone.now().date()


class AgentCommission(models.Model):
    STATUS_CHOICES = (
        ('pending','Pending'), ('approved','Approved'),
        ('paid','Paid'), ('on_hold','On Hold'),
    )
    booking         = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='commissions')
    agent           = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                         related_name='commissions')
    commission_pct  = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    commission_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    approved_by     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                         null=True, blank=True, related_name='approved_commissions')
    paid_date       = models.DateField(null=True, blank=True)
    payment_proof   = models.FileField(upload_to='commission_proofs/', blank=True, null=True)
    notes           = models.TextField(blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Commission {self.commission_pct}% – {self.booking.booking_number}"


class BookingDocument(models.Model):
    DOC_TYPES = (
        ('sale_deed','Sale Deed'), ('title_deed','Title Deed'),
        ('agreement','Agreement'), ('receipt','Receipt'),
        ('registration','Registration'), ('kyc','KYC Document'),
        ('other','Other'),
    )
    booking    = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='documents')
    doc_type   = models.CharField(max_length=30, choices=DOC_TYPES, default='other')
    title      = models.CharField(max_length=200)
    file       = models.FileField(upload_to='booking_documents/')
    uploaded_by= models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True)
    uploaded_at= models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} – {self.booking.booking_number}"


class SiteVisitRequest(models.Model):
    STATUS_CHOICES = (
        ('pending','Pending'), ('confirmed','Confirmed'),
        ('completed','Completed'), ('cancelled','Cancelled'),
    )
    project     = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='site_visits')
    name        = models.CharField(max_length=100)
    phone       = models.CharField(max_length=15)
    email       = models.EmailField(blank=True)
    visit_date  = models.DateField()
    visit_time  = models.TimeField()
    status      = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes       = models.TextField(blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name='site_visits')
    created_at  = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Visit – {self.name} – {self.visit_date}"


class PlotEnquiry(models.Model):
    plot       = models.ForeignKey(Plot, on_delete=models.CASCADE, related_name='enquiries')
    name       = models.CharField(max_length=100)
    phone      = models.CharField(max_length=15)
    email      = models.EmailField(blank=True)
    message    = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read    = models.BooleanField(default=False)

    def __str__(self):
        return f"Enquiry from {self.name} for Plot {self.plot.plot_number}"

    class Meta:
        verbose_name_plural = 'Plot Enquiries'


class NewsPost(models.Model):
    title      = models.CharField(max_length=300)
    slug       = models.SlugField(unique=True, blank=True)
    content    = models.TextField()
    image      = models.ImageField(upload_to='news/', blank=True, null=True)
    project    = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            import re
            self.slug = re.sub(r'[^a-z0-9]+', '-', self.title.lower())[:50]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-created_at']


# ─────────────────────────────────────────────────────────────────
#  APARTMENT / TOWER MODULE
# ─────────────────────────────────────────────────────────────────

class Tower(models.Model):
    project      = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='towers')
    name         = models.CharField(max_length=100, help_text='e.g. Tower A, Block 1')
    total_floors = models.IntegerField(default=10)
    units_per_floor = models.IntegerField(default=4)
    floor_plan   = models.ImageField(upload_to='floor_plans/', blank=True, null=True)
    description  = models.TextField(blank=True)
    order        = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return f"{self.project.name} – {self.name}"

    def get_stats(self):
        units = self.units.all()
        return {
            'total': units.count(),
            'available': units.filter(status='available').count(),
            'booked': units.filter(status__in=['booked', 'token']).count(),
            'sold': units.filter(status='sold').count(),
            'blocked': units.filter(status='blocked').count(),
        }


class ApartmentUnit(models.Model):
    UNIT_TYPES = (
        ('studio', 'Studio'),
        ('1bhk', '1 BHK'), ('2bhk', '2 BHK'), ('3bhk', '3 BHK'),
        ('4bhk', '4 BHK'), ('penthouse', 'Penthouse'), ('duplex', 'Duplex'),
        ('villa', 'Villa'), ('commercial', 'Commercial'),
    )
    STATUS_CHOICES = (
        ('available', 'Available'), ('blocked', 'Blocked'),
        ('token', 'Token Paid'), ('booked', 'Booked'),
        ('sold', 'Sold'), ('registered', 'Registered'),
    )
    FACING_CHOICES = (
        ('north','North'), ('south','South'), ('east','East'), ('west','West'),
        ('north_east','North East'), ('north_west','North West'),
        ('south_east','South East'), ('south_west','South West'),
    )
    tower        = models.ForeignKey(Tower, on_delete=models.CASCADE, related_name='units')
    floor_number = models.IntegerField()
    unit_number  = models.CharField(max_length=20)
    unit_type    = models.CharField(max_length=20, choices=UNIT_TYPES, default='2bhk')
    area_sqft    = models.DecimalField(max_digits=10, decimal_places=2)
    price_per_sqft = models.DecimalField(max_digits=12, decimal_places=2)
    facing       = models.CharField(max_length=20, choices=FACING_CHOICES, blank=True)
    status       = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    description  = models.TextField(blank=True)
    map_x        = models.IntegerField(default=0)
    map_y        = models.IntegerField(default=0)
    map_width    = models.IntegerField(default=80)
    map_height   = models.IntegerField(default=60)
    map_shape    = models.TextField(blank=True)
    hold_expiry  = models.DateTimeField(null=True, blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('tower', 'floor_number', 'unit_number')
        ordering = ['floor_number', 'unit_number']

    def __str__(self):
        return f"{self.tower.name} – Floor {self.floor_number} – {self.unit_number}"

    def get_total_price(self):
        return self.area_sqft * self.price_per_sqft

    def get_status_color(self):
        return {
            'available': '#27ae60', 'blocked': '#f39c12',
            'token': '#e67e22', 'booked': '#e74c3c',
            'sold': '#c0392b', 'registered': '#2980b9',
        }.get(self.status, '#95a5a6')

    def is_hold_expired(self):
        if self.status == 'blocked' and self.hold_expiry:
            return timezone.now() > self.hold_expiry
        return False


class PlotBlock(models.Model):
    plot         = models.ForeignKey(Plot, on_delete=models.CASCADE, related_name='blocks',
                                     null=True, blank=True)
    unit         = models.ForeignKey(ApartmentUnit, on_delete=models.CASCADE, related_name='blocks',
                                     null=True, blank=True)
    blocked_by   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                      related_name='plot_blocks')
    customer_name  = models.CharField(max_length=100, blank=True)
    customer_phone = models.CharField(max_length=15, blank=True)
    reason       = models.TextField(blank=True)
    expires_at   = models.DateTimeField()
    is_active    = models.BooleanField(default=True)
    converted_to_booking = models.BooleanField(default=False)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        target = f"Plot {self.plot.plot_number}" if self.plot else f"Unit {self.unit}"
        return f"Block – {target} – expires {self.expires_at:%d %b %Y %H:%M}"

    def is_expired(self):
        return timezone.now() > self.expires_at

    def minutes_remaining(self):
        delta = self.expires_at - timezone.now()
        return max(0, int(delta.total_seconds() / 60))

    def seconds_remaining(self):
        delta = self.expires_at - timezone.now()
        return max(0, int(delta.total_seconds()))
    
class LoginActivity(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='login_activities')
    login_time = models.DateTimeField(auto_now_add=True)
    ip_address = models.CharField(max_length=50, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    role = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ['-login_time']

    def __str__(self):
        return f"{self.user.username} – {self.login_time.strftime('%d %b %Y %H:%M')}"
    # ============================================================

    # ══════════════════════════════════════════════════════════════
# ADVANCED MODELS — இதை plots/models.py கோப்பின் கடைசியில் paste பண்ணுங்க
# ══════════════════════════════════════════════════════════════

import uuid as _uuid
from django.conf import settings


class PaymentSchedule(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('overdue', 'Overdue'),
        ('partially_paid', 'Partially Paid'),
    ]
    booking = models.ForeignKey(
        'Booking', on_delete=models.CASCADE, related_name='payment_schedules'
    )
    installment_number = models.PositiveIntegerField()
    due_date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_mode = models.CharField(max_length=50, blank=True, choices=[
        ('cash', 'Cash'), ('upi', 'UPI'), ('bank_transfer', 'Bank Transfer'),
        ('cheque', 'Cheque'), ('dd', 'DD'),
    ])
    transaction_id = models.CharField(max_length=100, blank=True)
    receipt_number = models.CharField(max_length=50, blank=True, null=True, unique=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['installment_number']

    def save(self, *args, **kwargs):
        if self.paid_amount >= self.amount:
            self.status = 'paid'
        elif self.paid_amount > 0:
            self.status = 'partially_paid'
        elif self.due_date < timezone.now().date() and self.status == 'pending':
            self.status = 'overdue'
        if self.status == 'paid' and not self.receipt_number:
            self.receipt_number = f"RCP-{_uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def balance(self):
        return self.amount - self.paid_amount

    def __str__(self):
        return f"EMI #{self.installment_number} - {self.booking}"


class Document(models.Model):
    DOC_TYPES = [
        ('agreement', 'Sale Agreement'),
        ('receipt', 'Payment Receipt'),
        ('id_proof', 'ID Proof'),
        ('address_proof', 'Address Proof'),
        ('noc', 'NOC'),
        ('ec', 'Encumbrance Certificate'),
        ('patta', 'Patta'),
        ('layout', 'Layout Plan'),
        ('other', 'Other'),
    ]
    # ✅ 'Booking' — உங்கள் actual model name
    booking = models.ForeignKey(
        'Booking', on_delete=models.CASCADE,
        related_name='advanced_documents', null=True, blank=True
    )
    doc_type = models.CharField(max_length=30, choices=DOC_TYPES)
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to='documents/%Y/%m/')
    file_size = models.PositiveIntegerField(default=0)
    # ✅ settings.AUTH_USER_MODEL — உங்கள் custom user model
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    is_verified = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_doc_type_display()} - {self.title}"


class LeadScore(models.Model):
    # ✅ 'PlotEnquiry' — உங்கள் actual model name (Enquiry இல்லை!)
    enquiry = models.OneToOneField(
        'PlotEnquiry', on_delete=models.CASCADE, related_name='lead_score'
    )
    score = models.IntegerField(default=0)
    grade = models.CharField(max_length=5, blank=True)
    site_visits_count = models.IntegerField(default=0)
    followups_count = models.IntegerField(default=0)
    response_rate = models.FloatField(default=0)
    budget_match = models.BooleanField(default=False)
    timeline_urgent = models.BooleanField(default=False)
    last_calculated = models.DateTimeField(auto_now=True)

    def calculate_score(self):
        score = 0
        score += min(self.site_visits_count * 15, 30)
        score += min(self.followups_count * 5, 20)
        score += int(self.response_rate * 20)
        if self.budget_match:
            score += 15
        if self.timeline_urgent:
            score += 10
        self.score = min(score, 100)
        if self.score >= 80:
            self.grade = 'A'
        elif self.score >= 60:
            self.grade = 'B'
        elif self.score >= 40:
            self.grade = 'C'
        else:
            self.grade = 'D'
        self.save()
        return self.score

    def __str__(self):
        return f"{self.enquiry} - Score: {self.score} ({self.grade})"


class NotificationLog(models.Model):
    CHANNEL_CHOICES = [('whatsapp', 'WhatsApp'), ('sms', 'SMS'), ('email', 'Email')]
    STATUS_CHOICES = [('sent', 'Sent'), ('failed', 'Failed'), ('pending', 'Pending')]
    TRIGGER_CHOICES = [
        ('booking_created', 'Booking Created'),
        ('payment_received', 'Payment Received'),
        ('payment_overdue', 'Payment Overdue'),
        ('visit_scheduled', 'Visit Scheduled'),
        ('document_ready', 'Document Ready'),
        ('manual', 'Manual'),
    ]
    recipient_name = models.CharField(max_length=200)
    recipient_phone = models.CharField(max_length=20)
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES)
    trigger = models.CharField(max_length=30, choices=TRIGGER_CHOICES)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)
    booking = models.ForeignKey(
        'Booking', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='notifications'
    )

    def __str__(self):
        return f"{self.channel} to {self.recipient_phone} - {self.status}"


class SiteVisitFeedback(models.Model):
    INTEREST_LEVEL = [
        (1, 'Not Interested'), (2, 'Low Interest'),
        (3, 'Moderate Interest'), (4, 'High Interest'),
        (5, 'Very High - Ready to Book'),
    ]
    # ✅ 'SiteVisitRequest' — உங்கள் actual model name (SiteVisit இல்லை!)
    site_visit = models.OneToOneField(
        'SiteVisitRequest', on_delete=models.CASCADE, related_name='feedback'
    )
    interest_level = models.IntegerField(choices=INTEREST_LEVEL)
    liked_aspects = models.TextField(blank=True)
    concerns = models.TextField(blank=True)
    follow_up_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback for {self.site_visit}"


class Referral(models.Model):
    STATUS = [
        ('pending', 'Pending'),
        ('converted', 'Converted'),
        ('paid', 'Commission Paid')
    ]
    referrer_name = models.CharField(max_length=200)
    referrer_phone = models.CharField(max_length=20)
    referred_customer = models.CharField(max_length=200)
    referred_phone = models.CharField(max_length=20)
    booking = models.ForeignKey(
        'Booking', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='referral'
    )
    commission_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS, default='pending')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.referrer_name} → {self.referred_customer}"


class AgentTarget(models.Model):
    # ✅ settings.AUTH_USER_MODEL — உங்கள் custom user model
    agent = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='targets'
    )
    month = models.DateField()
    target_bookings = models.IntegerField(default=0)
    target_revenue = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    target_enquiries = models.IntegerField(default=0)
    achieved_bookings = models.IntegerField(default=0)
    achieved_revenue = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    achieved_enquiries = models.IntegerField(default=0)

    class Meta:
        unique_together = ['agent', 'month']

    @property
    def booking_percent(self):
        if self.target_bookings:
            return round((self.achieved_bookings / self.target_bookings) * 100, 1)
        return 0

    @property
    def revenue_percent(self):
        if self.target_revenue:
            return round((float(self.achieved_revenue) / float(self.target_revenue)) * 100, 1)
        return 0

    def __str__(self):
        return f"{self.agent.username} - {self.month.strftime('%b %Y')}"

class VisitorLead(models.Model):
    STATUS_CHOICES = [
        ('new', 'New'),
        ('contacted', 'Contacted'),
        ('interested', 'Interested'),
        ('not_interested', 'Not Interested'),
        ('converted', 'Converted'),
        ('follow_up', 'Follow Up'),
    ]
    SOURCE_CHOICES = [
        ('website_contact', 'Website Contact Form'),
        ('site_visit', 'Site Visit Request'),
        ('walk_in', 'Walk In'),
        ('phone', 'Phone Call'),
        ('referral', 'Referral'),
        ('social_media', 'Social Media'),
    ]

    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    message = models.TextField(blank=True)
    project_interest = models.ForeignKey(
        'Project', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='visitor_leads'
    )
    project_interest_text = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new')
    source = models.CharField(max_length=30, choices=SOURCE_CHOICES, default='website_contact')
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='assigned_leads'
    )
    follow_up_date = models.DateField(null=True, blank=True)
    call_notes = models.TextField(blank=True)
    called_count = models.PositiveIntegerField(default=0)
    last_called = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} — {self.phone} ({self.get_status_display()})"














