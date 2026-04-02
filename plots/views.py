import json
import uuid
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.db.models import Q, Sum, Count
from django.utils import timezone
from datetime import timedelta, date
from django.views.decorators.http import require_POST

from .models import (Project, Plot, PlotCategory, Tower, ApartmentUnit, PlotBlock,
                     Booking, BookingPayment, AgentCommission, BookingDocument,
                     PaymentReminder, InstallmentPlan, InstallmentMilestone,
                     SiteVisitRequest, PlotEnquiry, NewsPost,
                     # ── NEW ADVANCED MODELS ──
                     PaymentSchedule, Document, LeadScore,
                     NotificationLog, SiteVisitFeedback, Referral, AgentTarget)


def agent_required(view_func):
    from functools import wraps
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login_choice')
        if not (request.user.is_agent() or request.user.is_superuser):
            messages.error(request, 'Agent access required.')
            return redirect('plots:sitemap')
        return view_func(request, *args, **kwargs)
    return wrapper


def _release_expired_blocks():
    expired = PlotBlock.objects.filter(is_active=True, expires_at__lt=timezone.now())
    for block in expired:
        block.is_active = False
        block.save()
        if block.plot and block.plot.status == 'blocked':
            block.plot.status = 'available'
            block.plot.hold_expiry = None
            block.plot.save()
        if block.unit and block.unit.status == 'blocked':
            block.unit.status = 'available'
            block.unit.hold_expiry = None
            block.unit.save()


def _release_expired_reservations():
    Plot.objects.filter(
        status='reserved',
        hold_expiry__lt=timezone.now(),
        hold_expiry__isnull=False
    ).update(status='available', hold_expiry=None)


def landing_page(request):
    projects = Project.objects.filter(is_active=True)[:6]
    news = NewsPost.objects.filter(is_published=True)[:3]
    stats = {
        'projects': Project.objects.filter(is_active=True).count(),
        'plots': Plot.objects.count(),
        'sold': Plot.objects.filter(status__in=['sold', 'booked', 'registered']).count(),
    }
    context = {
        'projects': projects,
        'news': news,
        'stats': stats,
        'default_testimonials': [
            {'name': 'Ahmed Khan', 'location': 'Tirunelveli', 'message': 'Excellent service and transparent dealings. Got my dream plot at a great price!'},
            {'name': 'Priya Sharma', 'location': 'Pirancheri', 'message': 'Best real estate developers in Tirunelveli. Very professional and trustworthy.'},
            {'name': 'Rajan M', 'location': 'Kondanagaram', 'message': 'DTCP approved plots with clear documentation. Highly satisfied with the service.'},
        ]
    }
    return render(request, 'index.html', context)


@login_required(login_url='/accounts/')
def sitemap_list(request):
    projects = Project.objects.filter(is_active=True)
    return render(request, 'plots/project_list.html', {'projects': projects})


# ─────────────────────────────────────────────────────────────────
# PERMISSION LOGIC:
#   • Admin / Superuser  → can edit ALL plots
#   • Agent              → can only edit plots THEY booked
#   • Other agents       → see a locked notice, cannot change status
# ─────────────────────────────────────────────────────────────────
@login_required(login_url='/accounts/')
def sitemap(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots   = project.plots.all()
    is_agent = request.user.is_agent() or request.user.is_superuser
    is_admin = request.user.is_superuser or request.user.is_staff
    stats    = project.get_stats()
    _release_expired_blocks()
    _release_expired_reservations()

    # Plots booked by THIS agent (they own these)
    agent_booked_plot_ids = list(
        Booking.objects.filter(agent=request.user, plot__project=project)
                       .values_list('plot_id', flat=True)
    )

    # "Locked" plots = plots with a non-available status OR any booking record.
    # These are plots another agent should NOT be able to touch.
    booked_by_record = list(
        Booking.objects.filter(plot__project=project)
                       .values_list('plot_id', flat=True)
    )
    booked_by_status = list(
        plots.exclude(status='available').values_list('id', flat=True)
    )
    all_booked_plot_ids = list(set(booked_by_record) | set(booked_by_status))

    plot_data = []
    for p in plots:
        block = p.blocks.filter(is_active=True).first()
        plot_data.append({
            'id': p.id, 'number': p.plot_number, 'status': p.status,
            'color': p.get_status_color(), 'area': str(p.area),
            'price': str(p.price_per_sqyard), 'total_price': str(p.get_total_price()),
            'facing': p.get_facing_display() if p.facing else '',
            'dimensions': p.dimensions,
            'x': p.map_x, 'y': p.map_y, 'w': p.map_width, 'h': p.map_height,
            'shape': p.map_shape,
            'block_expires': block.expires_at.isoformat() if block else None,
            'block_seconds': block.seconds_remaining() if block else None,
        })

    return render(request, 'plots/sitemap.html', {
        'project': project, 'plots': plots,
        'is_agent': is_agent,
        'is_admin': is_admin,
        'agent_booked_plot_ids': agent_booked_plot_ids,
        'all_booked_plot_ids': all_booked_plot_ids,
        'stats': stats,
        'plot_data_json': json.dumps(plot_data),
    })


@login_required(login_url='/accounts/')
def plot_detail(request, plot_id):
    plot = get_object_or_404(Plot, id=plot_id)
    return render(request, 'plots/plot_detail.html', {'plot': plot})


@login_required(login_url='/accounts/')
def plot_detail_ajax(request, plot_id):
    plot = get_object_or_404(Plot, id=plot_id)
    is_agent = request.user.is_agent() or request.user.is_superuser
    block = plot.blocks.filter(is_active=True).first()
    return JsonResponse({
        'id': plot.id, 'number': plot.plot_number,
        'status': plot.status, 'status_display': plot.get_status_display(),
        'status_color': plot.get_status_color(),
        'area': str(plot.area), 'price_per_sqyard': str(plot.price_per_sqyard),
        'total_price': str(plot.get_total_price()),
        'facing': plot.get_facing_display() if plot.facing else '',
        'dimensions': plot.dimensions or '',
        'road_width': str(plot.road_width) if plot.road_width else '',
        'description': plot.description,
        'category': plot.category.name if plot.category else '',
        'cat_color': plot.category.color if plot.category else '#3498db',
        'project': plot.project.name, 'is_agent': is_agent,
        'tower_block': plot.tower_block,
        'block_expires': block.expires_at.isoformat() if block else None,
        'block_seconds': block.seconds_remaining() if block else None,
        'block_customer': block.customer_name if block else '',
    })


@login_required(login_url='/accounts/')
def submit_enquiry(request, plot_id):
    if request.method == 'POST':
        plot = get_object_or_404(Plot, id=plot_id)
        PlotEnquiry.objects.create(
            plot=plot, name=request.POST.get('name', ''),
            phone=request.POST.get('phone', ''),
            email=request.POST.get('email', ''),
            message=request.POST.get('message', ''),
        )
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})


@agent_required
def agent_dashboard(request):
    projects = Project.objects.filter(is_active=True)
    recent_bookings = Booking.objects.select_related('plot', 'customer').order_by('-booking_date')[:10]
    pending_enquiries = PlotEnquiry.objects.filter(is_read=False).order_by('-created_at')[:10]
    pending_visits = SiteVisitRequest.objects.filter(status='pending').order_by('visit_date')[:10]
    active_blocks = PlotBlock.objects.filter(is_active=True, expires_at__gt=timezone.now()).order_by('expires_at')[:10]
    overdue_reminders = PaymentReminder.objects.filter(status='pending', due_date__lt=timezone.now().date()).count()
    commissions_pending = AgentCommission.objects.filter(agent=request.user, status='pending').aggregate(total=Sum('commission_amount'))['total'] or 0
    _release_expired_blocks()
    _release_expired_reservations()

    return render(request, 'plots/agent_dashboard.html', {
        'projects': projects, 'recent_bookings': recent_bookings,
        'pending_enquiries': pending_enquiries, 'pending_visits': pending_visits,
        'active_blocks': active_blocks, 'overdue_reminders': overdue_reminders,
        'commissions_pending': commissions_pending,
    })


@agent_required
def update_plot_status(request, plot_id):
    if request.method == 'POST':
        plot = get_object_or_404(Plot, id=plot_id)
        user = request.user

        # ── PERMISSION CHECK ───────────────────────────────────────
        # Admin/superuser → always allowed
        # Plot has NO booking → any agent can update (e.g. mark as sold/booked)
        # Plot booked by THIS agent → allowed
        # Plot booked by a DIFFERENT agent → denied
        is_admin = user.is_superuser or user.is_staff
        if not is_admin:
            # Plot is "locked" if it has a non-available status OR a booking record
            plot_has_booking = Booking.objects.filter(plot=plot).exists()
            plot_is_taken    = plot.status != 'available' or plot_has_booking
            if plot_is_taken:
                is_booking_agent = Booking.objects.filter(agent=user, plot=plot).exists()
                if not is_booking_agent:
                    return JsonResponse({
                        'success': False,
                        'message': 'Permission denied. Only the booking agent or admin can update this plot status.',
                    }, status=403)
        # ──────────────────────────────────────────────────────────

        new_status = request.POST.get('status')
        if new_status in dict(Plot.STATUS_CHOICES):
            plot.status = new_status
            if new_status == 'reserved':
                plot.hold_expiry = timezone.now() + timedelta(hours=24)
            else:
                plot.hold_expiry = None
            plot.save()

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/x-www-form-urlencoded':
            return JsonResponse({
                'success': True,
                'status': plot.status,
                'status_display': plot.get_status_display(),
                'color': plot.get_status_color(),
                'hold_expiry': plot.hold_expiry.isoformat() if plot.hold_expiry else None,
                'message': f'Plot {plot.plot_number} set to {plot.get_status_display()}' +
                           (' — auto-releases in 24 hours' if new_status == 'reserved' else ''),
            })

        messages.success(request, f'Plot {plot.plot_number} updated.')
        return redirect('plots:sitemap', project_id=plot.project.id)

    return JsonResponse({'success': False, 'message': 'POST required'})


@agent_required
def add_plot(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        Plot.objects.create(project=project, plot_number=request.POST.get('plot_number'),
            area=request.POST.get('area', 200), price_per_sqyard=request.POST.get('price_per_sqyard', 2500),
            facing=request.POST.get('facing', ''), dimensions=request.POST.get('dimensions', ''))
        messages.success(request, 'Plot added.')
        return redirect('plots:agent_dashboard')
    return render(request, 'plots/add_plot.html', {'project': project})


@agent_required
def edit_plot(request, plot_id):
    plot = get_object_or_404(Plot, id=plot_id)
    if request.method == 'POST':
        plot.plot_number = request.POST.get('plot_number', plot.plot_number)
        plot.area = request.POST.get('area', plot.area)
        plot.price_per_sqyard = request.POST.get('price_per_sqyard', plot.price_per_sqyard)
        plot.facing = request.POST.get('facing', plot.facing)
        plot.dimensions = request.POST.get('dimensions', plot.dimensions)
        plot.description = request.POST.get('description', plot.description)
        plot.save()
        messages.success(request, 'Plot updated.')
        return redirect('plots:agent_dashboard')
    return render(request, 'plots/edit_plot.html', {'plot': plot})


@agent_required
def create_booking(request, plot_id):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    plot = get_object_or_404(Plot, id=plot_id)

    if request.method == 'POST':
        phone = request.POST.get('new_phone', '').strip()
        first_name = request.POST.get('new_first_name', '').strip()

        customer = User.objects.filter(username=phone).first()
        if not customer:
            customer = User.objects.filter(phone=phone).first()

        if not customer:
            username = phone if phone else 'client_' + str(uuid.uuid4())[:8]
            if User.objects.filter(username=username).exists():
                username = username + '_' + str(uuid.uuid4())[:4]
            customer = User.objects.create_user(
                username=username,
                first_name=first_name,
                password='Muabra@123',
                role='user',
            )
            try:
                customer.phone = phone
                customer.save()
            except Exception:
                pass

        booking = Booking.objects.create(
            plot=plot,
            customer=customer,
            agent=request.user,
            agreed_price=request.POST.get('agreed_price', plot.get_total_price()),
            token_amount=request.POST.get('token_amount', 0),
            other_charges=request.POST.get('other_charges', 0),
            discount=request.POST.get('discount', 0),
            notes=request.POST.get('notes', ''),
            status='token' if float(request.POST.get('token_amount', 0)) > 0 else 'enquiry',
        )
        plot.status = 'booked'
        plot.save()

        comm_pct = float(request.POST.get('commission_pct', 0))
        if comm_pct > 0:
            AgentCommission.objects.create(
                booking=booking, agent=request.user,
                commission_pct=comm_pct,
                commission_amount=booking.agreed_price * Decimal(str(comm_pct)) / 100,
            )

        messages.success(request, f'Booking {booking.booking_number} created!')
        return redirect('plots:booking_detail', booking_id=booking.id)

    customers = User.objects.filter(role__in=['user', 'customer']).order_by('first_name')
    plans = plot.project.installment_plans.all()
    available_plots = Plot.objects.filter(project=plot.project, status__in=['available', 'reserved'])
    return render(request, 'plots/create_booking.html', {
        'plot': plot, 'customers': customers,
        'plans': plans, 'available_plots': available_plots,
    })


@agent_required
def booking_detail(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    import urllib.parse
    phone = ''
    try:
        phone = (booking.customer.phone or '').strip().replace(' ', '').replace('-', '')
        if phone.startswith('0'):
            phone = '91' + phone[1:]
        elif phone and not phone.startswith('91'):
            phone = '91' + phone
    except Exception:
        pass

    message = f"""🏡 *Muabra City Developers*
Booking Confirmation ✅

📋 Booking No: *{booking.booking_number}*
👤 Client: *{booking.customer.get_full_name() or booking.customer.username}*
🏗️ Project: *{booking.plot.project.name}*
📍 Plot No: *{booking.plot.plot_number}*
📐 Area: *{booking.plot.area_cent} cent*
💰 Total Amount: *₹{booking.agreed_price:,.0f}*
🪙 Token Paid: *₹{booking.token_amount:,.0f}*
📅 Date: *{booking.booking_date.strftime('%d %b %Y') if booking.booking_date else ''}*
🧑‍💼 Agent: *{booking.agent.get_full_name() or booking.agent.username}*

For queries: 📞 9490980123
_Muabra City Developers_"""

    whatsapp_url = f"https://wa.me/{phone}?text={urllib.parse.quote(message)}" if phone else ''

    return render(request, 'plots/booking_detail.html', {
        'booking': booking,
        'payments': booking.payments.all().order_by('-payment_date'),
        'documents': booking.documents.all(),
        'reminders': booking.reminders.all(),
        'commissions': booking.commissions.all(),
        'whatsapp_url': whatsapp_url,
        'whatsapp_phone': phone,
    })


@agent_required
def booking_list(request):
    q = request.GET.get('q', '')
    status = request.GET.get('status', '')
    bookings = Booking.objects.select_related('plot', 'customer', 'plot__project').order_by('-booking_date')
    if q:
        bookings = bookings.filter(
            Q(booking_number__icontains=q) |
            Q(customer__first_name__icontains=q) |
            Q(plot__plot_number__icontains=q)
        )
    if status:
        bookings = bookings.filter(status=status)
    return render(request, 'plots/booking_list.html', {
        'bookings': bookings, 'q': q, 'status_filter': status
    })


@agent_required
def add_payment(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        amount = request.POST.get('amount')
        payment_type = request.POST.get('payment_type', 'installment')
        payment_mode = request.POST.get('payment_mode', 'cash')
        transaction_ref = request.POST.get('transaction_id') or request.POST.get('transaction_ref', '')
        notes = request.POST.get('notes', '')
        payment_date = timezone.now().date()

        BookingPayment.objects.create(
            booking=booking, amount=amount,
            payment_type=payment_type, payment_mode=payment_mode,
            transaction_ref=transaction_ref, notes=notes, payment_date=payment_date,
        )
        messages.success(request, f'Payment ₹{amount} added!')
        return redirect('plots:booking_detail', booking_id)


@agent_required
def enquiries_list(request):
    enquiries = PlotEnquiry.objects.select_related('plot', 'plot__project').order_by('-created_at')
    PlotEnquiry.objects.filter(is_read=False).update(is_read=True)
    return render(request, 'plots/enquiries.html', {'enquiries': enquiries})


# ── FEATURE 1: CONDITIONAL PLOT BLOCKING ─────────────────────────

@agent_required
def block_plot(request, plot_id):
    plot = get_object_or_404(Plot, id=plot_id)
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except Exception:
            data = request.POST
        hours = int(data.get('hours', 0))
        minutes = int(data.get('minutes', 30))
        expires_at = timezone.now() + timedelta(hours=hours, minutes=minutes)
        plot.blocks.filter(is_active=True).update(is_active=False)
        block = PlotBlock.objects.create(
            plot=plot, blocked_by=request.user,
            customer_name=data.get('customer_name', ''),
            customer_phone=data.get('customer_phone', ''),
            reason=data.get('reason', ''),
            expires_at=expires_at,
        )
        plot.status = 'blocked'
        plot.hold_expiry = expires_at
        plot.save()
        return JsonResponse({
            'success': True, 'block_id': block.id,
            'expires_at': expires_at.isoformat(),
            'seconds_remaining': block.seconds_remaining(),
            'message': f'Plot {plot.plot_number} blocked until {expires_at.strftime("%d %b %H:%M")}',
        })
    return JsonResponse({'success': False, 'error': 'POST required'})


@agent_required
def release_block(request, block_id):
    block = get_object_or_404(PlotBlock, id=block_id)
    block.is_active = False
    block.save()
    if block.plot:
        block.plot.status = 'available'
        block.plot.hold_expiry = None
        block.plot.save()
    if block.unit:
        block.unit.status = 'available'
        block.unit.hold_expiry = None
        block.unit.save()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True})
    messages.success(request, 'Block released.')
    return redirect('plots:blocks_dashboard')


@agent_required
def blocks_dashboard(request):
    _release_expired_blocks()
    active_blocks = PlotBlock.objects.filter(
        is_active=True, expires_at__gt=timezone.now()
    ).select_related('plot', 'unit', 'blocked_by').order_by('expires_at')
    expired_today = PlotBlock.objects.filter(
        is_active=False, created_at__date=timezone.now().date()
    ).select_related('plot', 'unit', 'blocked_by').order_by('-created_at')[:20]
    return render(request, 'plots/blocks_dashboard.html', {
        'active_blocks': active_blocks, 'expired_today': expired_today,
    })


def block_status_api(request, block_id):
    try:
        block = PlotBlock.objects.get(id=block_id)
        if block.is_expired() and block.is_active:
            _release_expired_blocks()
        return JsonResponse({
            'seconds_remaining': block.seconds_remaining(),
            'is_active': block.is_active,
            'is_expired': block.is_expired()
        })
    except PlotBlock.DoesNotExist:
        return JsonResponse({'error': 'Not found'}, status=404)


# ── FEATURE 2: APARTMENT / TOWER MANAGEMENT ───────────────────────

@login_required(login_url='/accounts/')
def apartment_towers(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    towers = project.towers.all()
    tower_stats = [(t, t.get_stats()) for t in towers]
    return render(request, 'plots/apartment_towers.html', {
        'project': project, 'tower_stats': tower_stats,
        'is_agent': request.user.is_agent() or request.user.is_superuser,
    })


@agent_required
def add_tower(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        tower = Tower.objects.create(
            project=project, name=request.POST.get('name'),
            total_floors=int(request.POST.get('total_floors', 10)),
            units_per_floor=int(request.POST.get('units_per_floor', 4)),
            description=request.POST.get('description', ''),
            order=Tower.objects.filter(project=project).count(),
        )
        if request.POST.get('auto_create') == 'yes':
            unit_types = request.POST.get('unit_types', '2bhk').split(',')
            price = float(request.POST.get('price_per_sqft', 3000))
            area = float(request.POST.get('unit_area', 1000))
            for floor in range(1, tower.total_floors + 1):
                for i in range(1, tower.units_per_floor + 1):
                    unit_num = f"{tower.name[0]}-{floor}{i:02d}"
                    utype = unit_types[(i - 1) % len(unit_types)].strip()
                    ApartmentUnit.objects.create(
                        tower=tower, floor_number=floor, unit_number=unit_num,
                        unit_type=utype, area_sqft=area, price_per_sqft=price,
                    )
        messages.success(request, f'Tower "{tower.name}" created successfully.')
        return redirect('plots:apartment_towers', project_id=project_id)
    return render(request, 'plots/add_tower.html', {'project': project})


@login_required(login_url='/accounts/')
def tower_floor_plan(request, tower_id, floor=None):
    tower = get_object_or_404(Tower, id=tower_id)
    floors = sorted(set(tower.units.values_list('floor_number', flat=True)))
    if floor is None:
        floor = floors[0] if floors else 1
    floor = int(floor)
    units = tower.units.filter(floor_number=floor)
    is_agent = request.user.is_agent() or request.user.is_superuser
    _release_expired_blocks()
    unit_data = []
    for u in units:
        block = u.blocks.filter(is_active=True).first()
        unit_data.append({
            'id': u.id, 'number': u.unit_number, 'floor': u.floor_number,
            'type': u.unit_type, 'type_display': u.get_unit_type_display(),
            'area': str(u.area_sqft), 'price': str(u.price_per_sqft),
            'total_price': str(u.get_total_price()),
            'facing': u.get_facing_display() if u.facing else '',
            'status': u.status, 'color': u.get_status_color(),
            'x': u.map_x, 'y': u.map_y, 'w': u.map_width, 'h': u.map_height,
            'shape': u.map_shape,
            'block_seconds': block.seconds_remaining() if block else None,
        })
    floor_stats = {}
    all_units = tower.units.all()
    for f in floors:
        fu = all_units.filter(floor_number=f)
        floor_stats[f] = {
            'total': fu.count(),
            'available': fu.filter(status='available').count(),
            'booked': fu.filter(status__in=['booked', 'token', 'sold']).count()
        }
    return render(request, 'plots/tower_floor_plan.html', {
        'tower': tower, 'project': tower.project, 'current_floor': floor,
        'floors': floors, 'floor_stats': floor_stats, 'units': units,
        'unit_data_json': json.dumps(unit_data), 'is_agent': is_agent,
    })


@login_required(login_url='/accounts/')
def unit_detail_ajax(request, unit_id):
    unit = get_object_or_404(ApartmentUnit, id=unit_id)
    is_agent = request.user.is_agent() or request.user.is_superuser
    block = unit.blocks.filter(is_active=True).first()
    return JsonResponse({
        'id': unit.id, 'number': unit.unit_number, 'floor': unit.floor_number,
        'type': unit.get_unit_type_display(), 'area': str(unit.area_sqft),
        'price': str(unit.price_per_sqft), 'total_price': str(unit.get_total_price()),
        'facing': unit.get_facing_display() if unit.facing else '',
        'status': unit.status, 'status_display': unit.get_status_display(),
        'status_color': unit.get_status_color(),
        'tower': unit.tower.name, 'project': unit.tower.project.name,
        'is_agent': is_agent,
        'block_seconds': block.seconds_remaining() if block else None,
        'block_customer': block.customer_name if block else '',
    })


@agent_required
def block_unit(request, unit_id):
    unit = get_object_or_404(ApartmentUnit, id=unit_id)
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except Exception:
            data = request.POST
        expires_at = timezone.now() + timedelta(
            hours=int(data.get('hours', 0)),
            minutes=int(data.get('minutes', 30))
        )
        unit.blocks.filter(is_active=True).update(is_active=False)
        block = PlotBlock.objects.create(
            unit=unit, blocked_by=request.user,
            customer_name=data.get('customer_name', ''),
            customer_phone=data.get('customer_phone', ''),
            reason=data.get('reason', ''), expires_at=expires_at,
        )
        unit.status = 'blocked'
        unit.hold_expiry = expires_at
        unit.save()
        return JsonResponse({
            'success': True, 'block_id': block.id,
            'expires_at': expires_at.isoformat(),
            'seconds_remaining': block.seconds_remaining()
        })
    return JsonResponse({'success': False})


# ── FEATURE 3: AGENT COMMISSION TRACKING ─────────────────────────

@agent_required
def commission_dashboard(request):
    is_admin = request.user.is_superuser
    commissions = AgentCommission.objects.select_related('booking', 'booking__plot', 'agent')
    if not is_admin:
        commissions = commissions.filter(agent=request.user)
    status_filter = request.GET.get('status', '')
    if status_filter:
        commissions = commissions.filter(status=status_filter)
    commissions = commissions.order_by('-created_at')
    totals = commissions.aggregate(
        total_amount=Sum('commission_amount'),
        pending=Sum('commission_amount', filter=Q(status='pending')),
        approved=Sum('commission_amount', filter=Q(status='approved')),
        paid=Sum('commission_amount', filter=Q(status='paid')),
    )
    return render(request, 'plots/commission_dashboard.html', {
        'commissions': commissions, 'totals': totals,
        'status_filter': status_filter, 'is_admin': is_admin,
    })


@agent_required
def add_commission(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        pct = Decimal(request.POST.get('commission_pct', 0))
        amount = Decimal(request.POST.get('commission_amount', 0))
        if pct and not amount:
            amount = booking.agreed_price * pct / 100
        AgentCommission.objects.create(
            booking=booking, agent=booking.agent or request.user,
            commission_pct=pct, commission_amount=amount,
            notes=request.POST.get('notes', ''),
        )
        messages.success(request, 'Commission added.')
    return redirect('plots:booking_detail', booking_id=booking_id)


@agent_required
def update_commission_status(request, commission_id):
    comm = get_object_or_404(AgentCommission, id=commission_id)
    if request.user.is_superuser:
        new_status = request.POST.get('status')
        if new_status in [c[0] for c in AgentCommission.STATUS_CHOICES]:
            comm.status = new_status
            if new_status == 'approved':
                comm.approved_by = request.user
            if new_status == 'paid':
                import datetime
                comm.paid_date = datetime.date.today()
            comm.save()
            messages.success(request, f'Commission updated to {new_status}.')
    return redirect('plots:commission_dashboard')


# ── FEATURE 4: SITE VISIT BOOKING ────────────────────────────────

def book_site_visit(request, project_id):
    project = get_object_or_404(Project, id=project_id)

    if request.method == 'POST':
        name       = request.POST.get('name', '').strip()
        phone      = request.POST.get('phone', '').strip()
        email      = request.POST.get('email', '').strip()
        visit_date = request.POST.get('visit_date', '').strip()
        visit_time = request.POST.get('visit_time', '').strip()
        notes      = request.POST.get('notes', '').strip()
        is_ajax    = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        if name and phone and visit_date:
            try:
                from datetime import datetime, time as dtime
                vdate = datetime.strptime(visit_date, '%Y-%m-%d').date()
                vtime = datetime.strptime(visit_time, '%H:%M').time() if visit_time else dtime(10, 0)

                SiteVisitRequest.objects.create(
                    project=project,
                    name=name,
                    phone=phone,
                    email=email,
                    visit_date=vdate,
                    visit_time=vtime,
                    notes=notes,
                )
            except Exception:
                pass

            try:
                from .models import VisitorLead
                VisitorLead.objects.create(
                    name=name,
                    phone=phone,
                    email=email,
                    message=f"Site Visit Request — Date: {visit_date} Time: {visit_time} Notes: {notes}",
                    project_interest=project,
                    source='site_visit',
                    status='new',
                    ip_address=request.META.get('REMOTE_ADDR'),
                )
            except Exception:
                pass

            if is_ajax:
                return JsonResponse({'success': True, 'message': 'Visit booked successfully!'})

            messages.success(request, '✅ Site visit booked! Our team will call you to confirm.')
            return redirect('/')

        else:
            if is_ajax:
                return JsonResponse({'success': False, 'message': 'Please fill Name, Phone and Date.'})
            messages.error(request, 'Please fill all required fields.')

    return render(request, 'plots/book_site_visit.html', {'project': project})


@agent_required
def site_visits(request):
    status_filter  = request.GET.get('status', '')
    project_filter = request.GET.get('project', '')

    visits = SiteVisitRequest.objects.select_related('project').order_by('-created_at')

    if status_filter:
        visits = visits.filter(status=status_filter)
    if project_filter:
        visits = visits.filter(project_id=project_filter)

    return render(request, 'plots/site_visits.html', {
        'visits':           visits,
        'projects':         Project.objects.all(),
        'status_filter':    status_filter,
        'project_filter':   project_filter,
        'today':            timezone.now().date(),
        'pending_count':    SiteVisitRequest.objects.filter(status='pending').count(),
        'completed_count':  SiteVisitRequest.objects.filter(status='completed').count(),
        'cancelled_count':  SiteVisitRequest.objects.filter(status='cancelled').count(),
    })


@agent_required
def site_visits_dashboard(request):
    status_filter = request.GET.get('status', '')
    visits = SiteVisitRequest.objects.select_related('project', 'assigned_to').order_by('visit_date', 'visit_time')
    if status_filter:
        visits = visits.filter(status=status_filter)
    today = timezone.now().date()
    today_visits = visits.filter(visit_date=today)
    upcoming = visits.filter(visit_date__gt=today, status='confirmed')
    pending_count = SiteVisitRequest.objects.filter(status='pending').count()
    from django.contrib.auth import get_user_model
    agents = get_user_model().objects.filter(role='agent')
    return render(request, 'plots/site_visits_dashboard.html', {
        'visits': visits, 'today_visits': today_visits,
        'upcoming': upcoming, 'agents': agents,
        'status_filter': status_filter, 'pending_count': pending_count, 'today': today,
    })


@agent_required
def update_site_visit(request, visit_id):
    visit = get_object_or_404(SiteVisitRequest, id=visit_id)
    if request.method == 'POST':
        visit.status = request.POST.get('status', visit.status)
        visit.notes = request.POST.get('notes', visit.notes)
        assigned_id = request.POST.get('assigned_to')
        if assigned_id:
            from django.contrib.auth import get_user_model
            try:
                visit.assigned_to = get_user_model().objects.get(id=assigned_id)
            except Exception:
                pass
        visit.save()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        messages.success(request, 'Visit updated.')
    return redirect('plots:site_visits_dashboard')


# ── FEATURE 5: PAYMENT REMINDERS & RECEIPTS ──────────────────────

@agent_required
def reminders_dashboard(request):
    status_filter = request.GET.get('status', '')
    reminders = PaymentReminder.objects.select_related(
        'booking', 'booking__plot', 'booking__customer'
    ).order_by('due_date')
    if status_filter:
        reminders = reminders.filter(status=status_filter)
    today = timezone.now().date()
    return render(request, 'plots/reminders_dashboard.html', {
        'reminders': reminders,
        'overdue': reminders.filter(status='pending', due_date__lt=today),
        'due_today': reminders.filter(status='pending', due_date=today),
        'upcoming': reminders.filter(status='pending', due_date__gt=today),
        'status_filter': status_filter,
    })


@agent_required
def add_reminder(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        import datetime
        PaymentReminder.objects.create(
            booking=booking, title=request.POST.get('title'),
            amount=request.POST.get('amount', 0),
            due_date=datetime.datetime.strptime(request.POST.get('due_date'), '%Y-%m-%d').date(),
            notes=request.POST.get('notes', ''),
        )
        messages.success(request, 'Reminder added.')
    return redirect('plots:booking_detail', booking_id=booking_id)


@agent_required
def add_document(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        BookingDocument.objects.create(
            booking=booking,
            title=request.POST.get('title', ''),
            document_type=request.POST.get('document_type', 'other'),
            notes=request.POST.get('notes', ''),
            uploaded_by=request.user,
            file=request.FILES.get('file'),
        )
        messages.success(request, 'Document added.')
    return redirect('plots:booking_detail', booking_id=booking_id)


@agent_required
def update_reminder_status(request, reminder_id):
    reminder = get_object_or_404(PaymentReminder, id=reminder_id)
    reminder.status = request.POST.get('status', 'done')
    reminder.save()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True})
    messages.success(request, 'Reminder updated.')
    return redirect('plots:reminders_dashboard')


@agent_required
def payment_receipt(request, payment_id):
    payment = get_object_or_404(BookingPayment, id=payment_id)
    return render(request, 'plots/payment_receipt.html', {'payment': payment})


@login_required(login_url='/accounts/')
def customer_portal(request):
    bookings = request.user.bookings.select_related('plot', 'plot__project').all()
    return render(request, 'plots/customer_portal.html', {'bookings': bookings})


@login_required(login_url='/accounts/')
def customer_booking_detail(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, customer=request.user)
    return render(request, 'plots/customer_booking_detail.html', {
        'booking': booking,
        'payments': booking.payments.filter(status='confirmed'),
        'reminders': booking.reminders.filter(status='pending'),
        'documents': booking.documents.all(),
    })


# ── MAP EDITOR VIEWS ──────────────────────────────────────────────

@agent_required
def map_editor(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots = project.plots.all().order_by('plot_number')
    plot_data = [{'id': p.id, 'number': p.plot_number, 'status': p.status,
                  'color': p.get_status_color(), 'x': p.map_x, 'y': p.map_y,
                  'w': p.map_width, 'h': p.map_height, 'shape': p.map_shape} for p in plots]
    return render(request, 'plots/map_editor.html', {
        'project': project, 'plots': plots, 'plot_data_json': json.dumps(plot_data)
    })


@agent_required
def save_plot_position(request, plot_id):
    if request.method == 'POST':
        plot = get_object_or_404(Plot, id=plot_id)
        try:
            data = json.loads(request.body)
            plot.map_shape = data.get('shape', '').strip()
            plot.map_x = int(data.get('x', 0))
            plot.map_y = int(data.get('y', 0))
            plot.map_width = int(data.get('w', 60))
            plot.map_height = int(data.get('h', 50))
            plot.save()
            return JsonResponse({'success': True, 'plot_id': plot_id, 'number': plot.plot_number})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False})


@agent_required
def bulk_create_plots(request, project_id):
    if request.method == 'POST':
        project = get_object_or_404(Project, id=project_id)
        try:
            data = json.loads(request.body)
            nums = data.get('plot_numbers', [])
            created = []
            for num in nums:
                num = str(num).strip()
                if num and not Plot.objects.filter(project=project, plot_number=num).exists():
                    p = Plot.objects.create(
                        project=project, plot_number=num, status='available',
                        area=data.get('default_area', 200),
                        price_per_sqyard=data.get('default_price', 2500)
                    )
                    created.append({'id': p.id, 'number': p.plot_number})
            return JsonResponse({'success': True, 'created': created, 'count': len(created)})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False})


@agent_required
def auto_grid_positions(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots = list(project.plots.all().order_by('plot_number'))
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            sx, sy = int(data.get('start_x', 40)), int(data.get('start_y', 70))
            pw, ph = int(data.get('plot_w', 80)), int(data.get('plot_h', 60))
            gx, gy = int(data.get('gap_x', 8)), int(data.get('gap_y', 8))
            cols = int(data.get('cols', 8))
            road_row = int(data.get('road_after_row', -1))
            road_h = int(data.get('road_h', 40))
            for i, p in enumerate(plots):
                row, col = i // cols, i % cols
                x = sx + col * (pw + gx)
                y = sy + row * (ph + gy)
                if road_row >= 0 and row >= road_row:
                    y += road_h
                p.map_x = x; p.map_y = y
                p.map_width = pw; p.map_height = ph
                p.map_shape = ''
                p.save()
            return JsonResponse({'success': True, 'updated': len(plots)})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    plot_data = [{'id': p.id, 'number': p.plot_number, 'x': p.map_x, 'y': p.map_y,
                  'w': p.map_width, 'h': p.map_height, 'shape': p.map_shape,
                  'color': p.get_status_color()} for p in plots]
    return render(request, 'plots/auto_grid.html', {
        'project': project, 'plots': plots,
        'plot_data_json': json.dumps(plot_data), 'total': len(plots)
    })


@agent_required
def import_coordinates(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots = project.plots.all().order_by('plot_number')
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            coords = data.get('coordinates', [])
            updated = 0
            errors = []
            for item in coords:
                plot_num = str(item.get('plot', item.get('number', ''))).strip()
                if not plot_num:
                    continue
                try:
                    p = Plot.objects.get(project=project, plot_number=plot_num)
                    p.map_x = int(item.get('x', 0))
                    p.map_y = int(item.get('y', 0))
                    p.map_width = int(item.get('w', item.get('width', 80)))
                    p.map_height = int(item.get('h', item.get('height', 60)))
                    p.map_shape = item.get('shape', '')
                    p.save()
                    updated += 1
                except Plot.DoesNotExist:
                    errors.append(f"Plot '{plot_num}' not found")
            return JsonResponse({'success': True, 'updated': updated, 'errors': errors})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    export = [{'plot': p.plot_number, 'x': p.map_x, 'y': p.map_y,
               'w': p.map_width, 'h': p.map_height, 'shape': p.map_shape} for p in plots]
    return render(request, 'plots/import_coords.html', {
        'project': project, 'plots': plots, 'export_json': json.dumps(export, indent=2)
    })


@agent_required
def grid_mapper(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots = project.plots.all().order_by('plot_number')
    plot_data = [{'id': p.id, 'number': p.plot_number, 'status': p.status,
                  'color': p.get_status_color(), 'x': p.map_x, 'y': p.map_y,
                  'w': p.map_width, 'h': p.map_height, 'shape': p.map_shape} for p in plots]
    return render(request, 'plots/grid_mapper.html', {
        'project': project, 'plots': plots, 'plot_data_json': json.dumps(plot_data)
    })


def compare_plots(request):
    projects = Project.objects.prefetch_related('plots').all()
    plots = []
    selected_ids = [None, None, None]
    for i, key in enumerate(['p1', 'p2', 'p3']):
        pid = request.GET.get(key)
        if pid:
            try:
                p = Plot.objects.get(id=int(pid))
                plots.append(p)
                selected_ids[i] = int(pid)
            except (Plot.DoesNotExist, ValueError):
                pass

    def _val(v):
        return float(v() if callable(v) else v)

    if plots:
        max_area = max(_val(p.area_cent) for p in plots)
        min_price = min(_val(p.price_per_cent) for p in plots)
        min_total = min(_val(p.area_cent) * _val(p.price_per_cent) for p in plots)
    else:
        max_area = min_price = min_total = 0

    return render(request, 'plots/compare_plots.html', {
        'projects': projects, 'plots': plots, 'selected_ids': selected_ids,
        'max_area': max_area, 'min_price': min_price, 'min_total': min_total,
    })


def emi_calculator(request):
    projects = Project.objects.prefetch_related('plots').all()
    return render(request, 'plots/emi_calculator.html', {
        'projects': projects, 'plots': True,
    })


# ═══════════════════════════════════════════════════════════════
#  ADVANCED FEATURES
# ═══════════════════════════════════════════════════════════════

@agent_required
def advanced_analytics(request):
    today = timezone.now().date()
    months_data = []

    for i in range(11, -1, -1):
        month_start = (today.replace(day=1) - timedelta(days=i * 30)).replace(day=1)
        month_end = (month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        bookings = Booking.objects.filter(
            agent=request.user,
            booking_date__range=[month_start, month_end]
        )
        months_data.append({
            'month': month_start.strftime('%b %Y'),
            'bookings': bookings.count(),
            'revenue': float(bookings.aggregate(s=Sum('agreed_price'))['s'] or 0),
        })

    funnel = {
        'total_enquiries': PlotEnquiry.objects.count(),
        'site_visits': SiteVisitRequest.objects.count(),
        'bookings': Booking.objects.filter(agent=request.user).count(),
    }

    plots_status = Plot.objects.filter(
        project__agent=request.user
    ).values('status').annotate(count=Count('id'))

    top_projects = Project.objects.filter(agent=request.user).annotate(
        total_rev=Sum('plots__bookings__agreed_price'),
        total_bookings=Count('plots__bookings')
    ).order_by('-total_rev')[:5]

    context = {
        'months_data_json': json.dumps(months_data),
        'funnel': funnel,
        'plots_status': json.dumps(list(plots_status)),
        'top_projects': top_projects,
        'conversion_rate': round(
            (funnel['bookings'] / funnel['total_enquiries'] * 100)
            if funnel['total_enquiries'] else 0, 1
        ),
    }
    return render(request, 'plots/advanced_analytics.html', context)


@agent_required
def emi_schedule(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    schedules = booking.payment_schedules.all()

    schedules.filter(
        due_date__lt=timezone.now().date(),
        status='pending'
    ).update(status='overdue')

    total_paid = schedules.filter(status='paid').aggregate(s=Sum('amount'))['s'] or 0
    total_pending = schedules.exclude(status='paid').aggregate(s=Sum('amount'))['s'] or 0
    overdue_count = schedules.filter(status='overdue').count()

    return render(request, 'plots/emi_schedule.html', {
        'booking': booking,
        'schedules': schedules,
        'total_paid': total_paid,
        'total_pending': total_pending,
        'overdue_count': overdue_count,
        'completion_percent': round(
            (float(total_paid) / float(booking.agreed_price) * 100)
            if booking.agreed_price else 0, 1
        ),
    })


@agent_required
@require_POST
def generate_emi_schedule(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    data = json.loads(request.body)

    down_payment = float(data.get('down_payment', 0))
    num_installments = int(data.get('installments', 12))
    start_date = date.fromisoformat(data.get('start_date'))

    booking.payment_schedules.all().delete()

    remaining = float(booking.agreed_price) - down_payment
    emi_amount = round(remaining / num_installments, 2)

    if down_payment > 0:
        PaymentSchedule.objects.create(
            booking=booking, installment_number=0,
            due_date=start_date, amount=down_payment, status='pending'
        )

    for i in range(1, num_installments + 1):
        PaymentSchedule.objects.create(
            booking=booking, installment_number=i,
            due_date=start_date + timedelta(days=30 * i),
            amount=emi_amount,
        )

    return JsonResponse({'success': True, 'message': f'{num_installments} EMIs generated!'})


@agent_required
@require_POST
def record_emi_payment(request, schedule_id):
    schedule = get_object_or_404(PaymentSchedule, id=schedule_id)
    data = json.loads(request.body)

    schedule.paid_amount += float(data.get('amount', 0))
    schedule.paid_date = timezone.now().date()
    schedule.payment_mode = data.get('payment_mode', '')
    schedule.transaction_id = data.get('transaction_id', '')
    schedule.notes = data.get('notes', '')
    schedule.save()

    _send_payment_whatsapp(schedule)

    return JsonResponse({
        'success': True,
        'new_status': schedule.status,
        'receipt': schedule.receipt_number
    })


@agent_required
def lead_scoring_dashboard(request):
    enquiries = PlotEnquiry.objects.all()

    for enq in enquiries:
        if not hasattr(enq, 'lead_score'):
            ls = LeadScore.objects.create(enquiry=enq)
            ls.site_visits_count = 0
            ls.calculate_score()

    grade_filter = request.GET.get('grade', '')
    if grade_filter:
        enquiries = enquiries.filter(lead_score__grade=grade_filter)

    enquiries = sorted(
        enquiries,
        key=lambda e: e.lead_score.score if hasattr(e, 'lead_score') else 0,
        reverse=True
    )

    return render(request, 'plots/lead_scoring.html', {
        'enquiries': enquiries,
        'grade_filter': grade_filter,
        'grade_counts': {
            'A': PlotEnquiry.objects.filter(lead_score__grade='A').count(),
            'B': PlotEnquiry.objects.filter(lead_score__grade='B').count(),
            'C': PlotEnquiry.objects.filter(lead_score__grade='C').count(),
            'D': PlotEnquiry.objects.filter(lead_score__grade='D').count(),
        }
    })


@agent_required
def export_bookings_excel(request):
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        return HttpResponse("Run: pip install openpyxl", status=400)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Bookings"

    header_fill = PatternFill("solid", fgColor="1E40AF")
    header_font = Font(color="FFFFFF", bold=True)

    headers = ['Booking ID', 'Customer', 'Phone', 'Project', 'Plot No',
               'Plot Size', 'Total Amount', 'Status', 'Date']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')

    bookings = Booking.objects.filter(agent=request.user).select_related('plot__project', 'customer')
    for row, b in enumerate(bookings, 2):
        ws.append([
            b.booking_number,
            b.customer.get_full_name() or b.customer.username,
            getattr(b.customer, 'phone', ''),
            b.plot.project.name if hasattr(b, 'plot') and b.plot else '',
            b.plot.plot_number if hasattr(b, 'plot') and b.plot else '',
            str(b.plot.area) if hasattr(b, 'plot') and b.plot else '',
            float(b.agreed_price),
            b.status,
            b.booking_date.strftime('%d-%m-%Y') if b.booking_date else '',
        ])

    for column in ws.columns:
        max_length = max(len(str(cell.value or '')) for cell in column)
        ws.column_dimensions[column[0].column_letter].width = max_length + 4

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="bookings_export.xlsx"'
    wb.save(response)
    return response


@agent_required
def export_enquiries_excel(request):
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        return HttpResponse("Run: pip install openpyxl", status=400)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Enquiries"

    header_fill = PatternFill("solid", fgColor="16A34A")
    header_font = Font(color="FFFFFF", bold=True)

    headers = ['ID', 'Name', 'Phone', 'Email', 'Message',
               'Plot', 'Project', 'Lead Score', 'Grade', 'Date']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')

    enquiries = PlotEnquiry.objects.select_related('plot__project').order_by('-created_at')
    for enq in enquiries:
        score = getattr(enq, 'lead_score', None)
        ws.append([
            enq.id, enq.name, enq.phone,
            getattr(enq, 'email', ''),
            getattr(enq, 'message', ''),
            enq.plot.plot_number if enq.plot else '',
            enq.plot.project.name if enq.plot else '',
            score.score if score else 0,
            score.grade if score else '',
            enq.created_at.strftime('%d-%m-%Y'),
        ])

    for column in ws.columns:
        max_length = max(len(str(cell.value or '')) for cell in column)
        ws.column_dimensions[column[0].column_letter].width = max_length + 4

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="enquiries_export.xlsx"'
    wb.save(response)
    return response


def _send_payment_whatsapp(schedule):
    TWILIO_SID = "your_account_sid"
    TWILIO_TOKEN = "your_auth_token"
    TWILIO_WHATSAPP = "whatsapp:+14155238886"

    customer_name = schedule.booking.customer.get_full_name() or schedule.booking.customer.username
    customer_phone = getattr(schedule.booking.customer, 'phone', '')

    message_body = f"""✅ *Payment Received - Muabra Realty*

Dear {customer_name},
Your payment of ₹{schedule.paid_amount:,.0f} has been received.
EMI #{schedule.installment_number} | Due: {schedule.due_date}
Receipt: {schedule.receipt_number}
Thank you! 🏠""".strip()

    status = 'pending'
    error = ''
    try:
        from twilio.rest import Client
        client = Client(TWILIO_SID, TWILIO_TOKEN)
        client.messages.create(
            from_=TWILIO_WHATSAPP,
            to=f"whatsapp:+91{customer_phone}",
            body=message_body
        )
        status = 'sent'
    except Exception as e:
        status = 'failed'
        error = str(e)

    NotificationLog.objects.create(
        recipient_name=customer_name,
        recipient_phone=customer_phone,
        channel='whatsapp',
        trigger='payment_received',
        message=message_body,
        status=status,
        error_message=error,
        booking=schedule.booking,
    )


@agent_required
def referral_manager(request):
    referrals = Referral.objects.filter(booking__agent=request.user)

    if request.method == 'POST':
        Referral.objects.create(
            referrer_name=request.POST.get('referrer_name'),
            referrer_phone=request.POST.get('referrer_phone'),
            referred_customer=request.POST.get('referred_customer'),
            referred_phone=request.POST.get('referred_phone'),
            commission_amount=request.POST.get('commission_amount', 0),
            notes=request.POST.get('notes', ''),
        )
        messages.success(request, 'Referral added!')
        return redirect('plots:referral_manager')

    return render(request, 'plots/referral_manager.html', {
        'referrals': referrals,
        'total_commission_pending': referrals.filter(status='pending').aggregate(
            s=Sum('commission_amount'))['s'] or 0,
        'total_commission_paid': referrals.filter(status='paid').aggregate(
            s=Sum('commission_amount'))['s'] or 0,
    })


@agent_required
def agent_performance(request):
    today = timezone.now().date()
    month_start = today.replace(day=1)

    target, _ = AgentTarget.objects.get_or_create(
        agent=request.user,
        month=month_start,
        defaults={
            'target_bookings': 10,
            'target_revenue': 5000000,
            'target_enquiries': 50
        }
    )

    target.achieved_bookings = Booking.objects.filter(
        agent=request.user,
        booking_date__gte=month_start
    ).count()
    target.achieved_revenue = Booking.objects.filter(
        agent=request.user,
        booking_date__gte=month_start
    ).aggregate(s=Sum('agreed_price'))['s'] or 0
    target.achieved_enquiries = PlotEnquiry.objects.filter(
        created_at__date__gte=month_start
    ).count()
    target.save()

    history = []
    for i in range(5, -1, -1):
        m = (today.replace(day=1) - timedelta(days=i * 30)).replace(day=1)
        t = AgentTarget.objects.filter(agent=request.user, month=m).first()
        history.append({
            'month': m.strftime('%b'),
            'bookings': t.achieved_bookings if t else 0,
            'revenue': float(t.achieved_revenue) if t else 0,
        })

    return render(request, 'plots/agent_performance.html', {
        'target': target,
        'history_json': json.dumps(history),
    })


@agent_required
def overdue_payments_api(request):
    overdue = PaymentSchedule.objects.filter(
        booking__agent=request.user,
        status='overdue'
    ).select_related('booking__customer')

    data = [{
        'id': s.id,
        'customer': s.booking.customer.get_full_name() or s.booking.customer.username,
        'phone': getattr(s.booking.customer, 'phone', ''),
        'emi_number': s.installment_number,
        'amount': float(s.amount),
        'due_date': s.due_date.strftime('%d-%m-%Y'),
        'days_overdue': (timezone.now().date() - s.due_date).days,
    } for s in overdue]

    return JsonResponse({'overdue': data, 'count': len(data)})


@agent_required
def global_search(request):
    query = request.GET.get('q', '').strip()
    results = {'bookings': [], 'enquiries': [], 'plots': []}

    if query and len(query) >= 2:
        results['bookings'] = Booking.objects.filter(
            agent=request.user
        ).filter(
            Q(booking_number__icontains=query) |
            Q(customer__first_name__icontains=query) |
            Q(customer__username__icontains=query)
        ).select_related('customer', 'plot')[:10]

        results['enquiries'] = PlotEnquiry.objects.filter(
            Q(name__icontains=query) |
            Q(phone__icontains=query)
        )[:10]

        results['plots'] = Plot.objects.filter(
            project__agent=request.user,
            plot_number__icontains=query
        )[:10]

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'bookings': [{
                'id': b.id,
                'name': b.customer.get_full_name() or b.customer.username,
                'phone': getattr(b.customer, 'phone', ''),
                'booking_number': b.booking_number,
            } for b in results['bookings']],
            'enquiries': [{
                'id': e.id,
                'name': e.name,
                'phone': e.phone,
            } for e in results['enquiries']],
            'plots': [{
                'id': p.id,
                'number': p.plot_number,
                'status': p.status,
            } for p in results['plots']],
        })

    return render(request, 'plots/search_results.html', {
        'query': query,
        'results': results,
    })


@agent_required
def document_manager(request, booking_id=None):
    if booking_id:
        booking = get_object_or_404(Booking, id=booking_id)
        documents = Document.objects.filter(booking=booking)
    else:
        booking = None
        documents = Document.objects.filter(
            booking__agent=request.user
        ).select_related('booking')

    if request.method == 'POST':
        doc = Document(
            booking=booking,
            doc_type=request.POST.get('doc_type', 'other'),
            title=request.POST.get('title', ''),
            uploaded_by=request.user,
            notes=request.POST.get('notes', '')
        )
        if request.FILES.get('file'):
            doc.file = request.FILES['file']
            doc.file_size = request.FILES['file'].size
        doc.save()
        messages.success(request, 'Document uploaded successfully!')
        if booking_id:
            return redirect('plots:booking_documents', booking_id=booking_id)
        return redirect('plots:document_manager')

    return render(request, 'plots/document_manager.html', {
        'booking': booking,
        'documents': documents,
        'doc_types': Document.DOC_TYPES,
    })


from .models import VisitorLead


def submit_contact_form(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        phone = request.POST.get('phone', '').strip()
        email = request.POST.get('email', '').strip()
        message = request.POST.get('message', '').strip()
        project_id = request.POST.get('project_interest', '').strip()

        if name and phone:
            lead = VisitorLead(
                name=name, phone=phone, email=email, message=message,
                source='website_contact',
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            if project_id and project_id != 'other':
                try:
                    lead.project_interest_id = int(project_id)
                except (ValueError, TypeError):
                    pass
            lead.save()

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'message': 'Thank you! Our team will contact you shortly.'})
            messages.success(request, '✅ Thank you! Our team will contact you shortly.')
        else:
            messages.error(request, 'Please fill in name and phone number.')

    return redirect('/')


@agent_required
def sales_leads_dashboard(request):
    status_filter = request.GET.get('status', '')
    source_filter = request.GET.get('source', '')
    search = request.GET.get('q', '').strip()

    leads = VisitorLead.objects.select_related('project_interest', 'assigned_to')

    if status_filter:
        leads = leads.filter(status=status_filter)
    if source_filter:
        leads = leads.filter(source=source_filter)
    if search:
        leads = leads.filter(Q(name__icontains=search) | Q(phone__icontains=search) | Q(email__icontains=search))

    leads = leads.order_by('-created_at')

    counts = {
        'total': VisitorLead.objects.count(),
        'new': VisitorLead.objects.filter(status='new').count(),
        'contacted': VisitorLead.objects.filter(status='contacted').count(),
        'interested': VisitorLead.objects.filter(status='interested').count(),
        'converted': VisitorLead.objects.filter(status='converted').count(),
        'follow_up': VisitorLead.objects.filter(status='follow_up').count(),
    }

    from django.contrib.auth import get_user_model
    agents = get_user_model().objects.filter(role='agent')

    return render(request, 'plots/sales_leads.html', {
        'leads': leads, 'counts': counts, 'agents': agents,
        'status_filter': status_filter, 'source_filter': source_filter, 'search': search,
        'status_choices': VisitorLead.STATUS_CHOICES,
        'source_choices': VisitorLead.SOURCE_CHOICES,
        'today': timezone.now().date(),
    })


@agent_required
def update_lead_status(request, lead_id):
    lead = get_object_or_404(VisitorLead, id=lead_id)
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except Exception:
            data = request.POST

        if 'status' in data:
            lead.status = data['status']
        if 'call_notes' in data:
            lead.call_notes = data['call_notes']
        if data.get('follow_up_date'):
            from datetime import datetime
            try:
                lead.follow_up_date = datetime.strptime(data['follow_up_date'], '%Y-%m-%d').date()
            except Exception:
                pass
        if data.get('assigned_to'):
            from django.contrib.auth import get_user_model
            try:
                lead.assigned_to_id = int(data['assigned_to'])
            except Exception:
                pass

        lead.save()

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True, 'status': lead.get_status_display()})
        messages.success(request, 'Lead updated!')
    return redirect('plots:sales_leads')


@agent_required
def mark_lead_called(request, lead_id):
    lead = get_object_or_404(VisitorLead, id=lead_id)
    lead.called_count += 1
    lead.last_called = timezone.now()
    if lead.status == 'new':
        lead.status = 'contacted'
    lead.save()
    return JsonResponse({'success': True, 'called_count': lead.called_count, 'status': lead.get_status_display()})


@agent_required
def add_lead_manually(request):
    if request.method == 'POST':
        VisitorLead.objects.create(
            name=request.POST.get('name', ''),
            phone=request.POST.get('phone', ''),
            email=request.POST.get('email', ''),
            message=request.POST.get('message', ''),
            source=request.POST.get('source', 'walk_in'),
            status='new',
        )
        messages.success(request, 'Lead added successfully!')
    return redirect('plots:sales_leads')


import requests
import base64
import hashlib
import hmac
import json as _json
import uuid
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt


def get_phonepe_token():
    if settings.PHONEPE_ENV == 'UAT':
        token_url = 'https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token'
    else:
        token_url = 'https://api.phonepe.com/apis/pg/v1/oauth/token'

    payload = {
        'client_id':     settings.PHONEPE_CLIENT_ID,
        'client_version': settings.PHONEPE_CLIENT_VERSION,
        'client_secret': settings.PHONEPE_CLIENT_SECRET,
        'grant_type':    'client_credentials',
    }

    response = requests.post(token_url, data=payload, timeout=30)
    data = response.json()
    return data.get('access_token', '')


@agent_required
def phonepe_initiate(request, schedule_id):
    from .models import PaymentSchedule
    schedule    = get_object_or_404(PaymentSchedule, id=schedule_id)
    amount_paise = int(schedule.balance * 100)
    merchant_order_id = f"MCD{schedule.id}{uuid.uuid4().hex[:8].upper()}"

    request.session[f'pp_{merchant_order_id}'] = {
        'schedule_id': schedule.id,
        'amount':      float(schedule.balance),
    }

    redirect_url = request.build_absolute_uri(
        f'/plots/payments/phonepe/status/{merchant_order_id}/'
    )

    if settings.PHONEPE_ENV == 'UAT':
        pay_url = 'https://api-preprod.phonepe.com/apis/pg-sandbox/checkout/v2/pay'
    else:
        pay_url = 'https://api.phonepe.com/apis/pg/checkout/v2/pay'

    try:
        token = get_phonepe_token()

        headers = {
            'Content-Type':  'application/json',
            'Authorization': f'O-Bearer {token}',
        }

        payload = {
            "merchantOrderId": merchant_order_id,
            "amount":          amount_paise,
            "expireAfter":     1800,
            "metaInfo": {
                "udf1": str(schedule.id),
                "udf2": schedule.booking.booking_number,
            },
            "paymentFlow": {
                "type": "PG_CHECKOUT",
                "message": f"Plot {schedule.booking.plot.plot_number} - {schedule.booking.plot.project.name}",
                "merchantUrls": {
                    "redirectUrl": redirect_url,
                }
            }
        }

        response  = requests.post(pay_url, headers=headers, json=payload, timeout=30)
        resp_data = response.json()

        if resp_data.get('redirectUrl'):
            return redirect(resp_data['redirectUrl'])
        else:
            err = resp_data.get('message', 'Unknown error')
            messages.error(request, f'❌ PhonePe error: {err}')
            return redirect('plots:payment_tracking')

    except Exception as e:
        messages.error(request, f'❌ Error: {str(e)}')
        return redirect('plots:payment_tracking')


def phonepe_status(request, merchant_order_id):
    if settings.PHONEPE_ENV == 'UAT':
        status_url = f'https://api-preprod.phonepe.com/apis/pg-sandbox/checkout/v2/order/{merchant_order_id}/status'
    else:
        status_url = f'https://api.phonepe.com/apis/pg/checkout/v2/order/{merchant_order_id}/status'

    try:
        token = get_phonepe_token()

        headers = {
            'Content-Type':  'application/json',
            'Authorization': f'O-Bearer {token}',
        }

        response  = requests.get(status_url, headers=headers, timeout=30)
        resp_data = response.json()

        state = resp_data.get('state', '')

        if state == 'COMPLETED':
            session_key = f'pp_{merchant_order_id}'
            txn_data    = request.session.get(session_key, {})
            schedule_id = txn_data.get('schedule_id')
            amount      = txn_data.get('amount', 0)

            if schedule_id:
                from .models import PaymentSchedule
                schedule = PaymentSchedule.objects.get(id=schedule_id)
                schedule.paid_amount    = (schedule.paid_amount or 0) + amount
                schedule.balance        = max(0, schedule.amount - schedule.paid_amount)
                schedule.payment_mode   = 'upi'
                schedule.transaction_id = merchant_order_id
                schedule.payment_date   = timezone.now().date()
                schedule.status         = 'paid' if schedule.balance == 0 else 'partial'
                schedule.save()

            messages.success(request, f'✅ Payment of ₹{amount:,.0f} successful!')
            return render(request, 'plots/payment_success.html', {
                'payment_id': merchant_order_id,
                'amount':     amount,
            })

        elif state == 'FAILED':
            messages.error(request, '❌ Payment failed. Please try again.')
            return redirect('plots:payment_tracking')

        else:
            messages.warning(request, f'⏳ Payment status: {state}. Please wait.')
            return redirect('plots:payment_tracking')

    except Exception as e:
        messages.error(request, f'❌ Status check error: {str(e)}')
        return redirect('plots:payment_tracking')


@csrf_exempt
def phonepe_callback(request):
    return JsonResponse({'success': True})


@agent_required
def payment_tracking(request):
    from django.db.models import Sum, Count, Q
    from django.utils import timezone

    PaymentSchedule.objects.filter(
        due_date__lt=timezone.now().date(),
        status='pending'
    ).update(status='overdue')

    status_filter = request.GET.get('status', '')
    method_filter = request.GET.get('method', '')
    search        = request.GET.get('q', '').strip()

    schedules = PaymentSchedule.objects.select_related(
        'booking__customer', 'booking__plot__project'
    ).filter(booking__agent=request.user)

    if status_filter:
        schedules = schedules.filter(status=status_filter)
    if method_filter:
        schedules = schedules.filter(payment_mode=method_filter)
    if search:
        schedules = schedules.filter(
            Q(booking__customer__first_name__icontains=search) |
            Q(booking__booking_number__icontains=search) |
            Q(booking__plot__plot_number__icontains=search)
        )

    schedules = schedules.order_by('-due_date')

    all_schedules = PaymentSchedule.objects.filter(booking__agent=request.user)
    today = timezone.now().date()
    month_start = today.replace(day=1)

    kpis = {
        'total_collected': all_schedules.filter(status='paid').aggregate(s=Sum('paid_amount'))['s'] or 0,
        'pending_amount':  all_schedules.filter(status='pending').aggregate(s=Sum('amount'))['s'] or 0,
        'overdue_amount':  all_schedules.filter(status='overdue').aggregate(s=Sum('amount'))['s'] or 0,
        'this_month':      all_schedules.filter(status='paid', payment_date__gte=month_start).aggregate(s=Sum('paid_amount'))['s'] or 0,
        'pending_count':   all_schedules.filter(status='pending').count(),
        'overdue_count':   all_schedules.filter(status='overdue').count(),
    }

    total = (kpis['total_collected'] or 0) + (kpis['pending_amount'] or 0) + (kpis['overdue_amount'] or 0)
    kpis['collection_rate'] = round(float(kpis['total_collected']) / float(total) * 100, 1) if total else 0

    monthly_data = []
    for i in range(5, -1, -1):
        from datetime import timedelta
        m_start = (today.replace(day=1) - timedelta(days=i * 30)).replace(day=1)
        m_end = (m_start + timedelta(days=32)).replace(day=1)
        collected = all_schedules.filter(
            status='paid',
            payment_date__gte=m_start,
            payment_date__lt=m_end
        ).aggregate(s=Sum('paid_amount'))['s'] or 0
        monthly_data.append({
            'month': m_start.strftime('%b'),
            'amount': float(collected),
        })

    import json
    return render(request, 'plots/payment_tracking.html', {
        'schedules': schedules,
        'kpis': kpis,
        'monthly_data_json': json.dumps(monthly_data),
        'status_filter': status_filter,
        'method_filter': method_filter,
        'search': search,
        'today': today,
    })


@agent_required
def record_payment(request):
    if request.method == 'POST':
        import json as _j
        try:
            data = _j.loads(request.body)
        except Exception:
            data = request.POST

        schedule_id  = data.get('schedule_id')
        amount       = float(data.get('amount', 0))
        payment_mode = data.get('payment_mode', 'cash')
        txn_id       = data.get('transaction_id', '')
        notes        = data.get('notes', '')

        try:
            schedule = PaymentSchedule.objects.get(id=schedule_id)
            schedule.paid_amount    = (schedule.paid_amount or 0) + amount
            schedule.balance        = max(0, float(schedule.amount) - float(schedule.paid_amount))
            schedule.payment_mode   = payment_mode
            schedule.transaction_id = txn_id
            schedule.notes          = notes
            schedule.payment_date   = timezone.now().date()
            schedule.status         = 'paid' if schedule.balance <= 0 else 'partial'
            schedule.save()
            return JsonResponse({
                'success': True,
                'message': f'₹{amount:,.0f} recorded!',
                'new_status': schedule.status,
            })
        except PaymentSchedule.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Schedule not found'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    return JsonResponse({'success': False, 'error': 'POST required'})


@agent_required
def send_payment_reminder(request, payment_id):
    import urllib.parse
    schedule = get_object_or_404(PaymentSchedule, id=payment_id)
    try:
        customer = schedule.booking.customer
        phone = getattr(customer, 'phone', '').strip().replace(' ', '').replace('-', '')
        if phone and not phone.startswith('91'):
            phone = '91' + phone

        msg = (
            f"🏡 *Muabra City Developers*\n\n"
            f"Dear {customer.get_full_name() or customer.username},\n\n"
            f"📅 EMI #{schedule.installment_number} due on {schedule.due_date}\n"
            f"💰 Amount: ₹{schedule.amount:,.0f}\n"
            f"📋 Booking: {schedule.booking.booking_number}\n\n"
            f"Please make your payment at the earliest.\n"
            f"📞 Contact: 9789715193"
        )
        wa_url = f"https://wa.me/{phone}?text={urllib.parse.quote(msg)}"
        return JsonResponse({'success': True, 'whatsapp_url': wa_url})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


def payment_success(request, payment_id):
    amount     = request.GET.get('amount', 0)
    booking_id = request.GET.get('booking_id', '')
    return render(request, 'plots/payment_success.html', {
        'payment_id': payment_id,
        'amount':     amount,
        'booking_id': booking_id,
    })


@agent_required
def phonepe_pay_booking(request, booking_id):
    from .models import Booking

    booking      = get_object_or_404(Booking, id=booking_id)
    amount       = float(request.GET.get('amount', 0))

    if amount <= 0:
        messages.error(request, '❌ Invalid amount')
        return redirect('plots:booking_detail', booking_id=booking_id)

    amount_paise      = int(amount * 100)
    merchant_order_id = f"MCD{booking_id}B{uuid.uuid4().hex[:8].upper()}"

    schedule = PaymentSchedule.objects.create(
        booking       = booking,
        installment_number = 0,
        amount        = amount,
        paid_amount   = 0,
        balance       = amount,
        due_date      = timezone.now().date(),
        payment_date  = timezone.now().date(),
        status        = 'pending',
        payment_mode  = 'online',
        transaction_id= merchant_order_id,
        notes         = 'PhonePe payment initiated',
    )

    request.session[f'pp_{merchant_order_id}'] = {
        'schedule_id': schedule.id,
        'booking_id':  booking_id,
        'amount':      amount,
    }
    request.session.modified = True

    redirect_url = request.build_absolute_uri(
        f'/plots/payments/phonepe/status/{merchant_order_id}/'
    )

    if settings.PHONEPE_ENV == 'UAT':
        pay_url = 'https://api-preprod.phonepe.com/apis/pg-sandbox/checkout/v2/pay'
    else:
        pay_url = 'https://api.phonepe.com/apis/pg/checkout/v2/pay'

    try:
        token = get_phonepe_token()

        payload = {
            "merchantOrderId": merchant_order_id,
            "amount":          amount_paise,
            "expireAfter":     1800,
            "metaInfo": {
                "udf1": str(booking_id),
                "udf2": str(schedule.id),
            },
            "paymentFlow": {
                "type":    "PG_CHECKOUT",
                "message": f"Booking {booking.booking_number} | Plot {booking.plot.plot_number}",
                "merchantUrls": {
                    "redirectUrl": redirect_url,
                }
            }
        }

        response  = requests.post(
            pay_url,
            headers={
                'Content-Type':  'application/json',
                'Authorization': f'O-Bearer {token}',
            },
            json=payload,
            timeout=30
        )
        resp_data = response.json()

        if resp_data.get('redirectUrl'):
            return redirect(resp_data['redirectUrl'])
        else:
            schedule.delete()
            messages.error(request, f"❌ PhonePe: {resp_data.get('message', 'Unknown error')}")
            return redirect('plots:booking_detail', booking_id=booking_id)

    except Exception as e:
        schedule.delete()
        messages.error(request, f'❌ Error: {str(e)}')
        return redirect('plots:booking_detail', booking_id=booking_id)