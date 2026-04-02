import json
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.contrib import messages
from django.db.models import Q, Sum, Count
from django.utils import timezone
from .models import (Project, Plot, PlotCategory, Booking, BookingPayment,
                     AgentCommission, BookingDocument, PaymentReminder,
                     InstallmentPlan, InstallmentMilestone, SiteVisitRequest,
                     PlotEnquiry, NewsPost)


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


def landing_page(request):
    projects = Project.objects.filter(is_active=True)[:6]
    news = NewsPost.objects.filter(is_published=True)[:3]
    stats = {
        'projects': Project.objects.filter(is_active=True).count(),
        'plots': Plot.objects.count(),
        'sold': Plot.objects.filter(status__in=['sold','booked','registered']).count(),
    }
    return render(request, 'plots/landing.html', {'projects': projects, 'news': news, 'stats': stats})


@login_required(login_url='/accounts/')
def sitemap_list(request):
    projects = Project.objects.filter(is_active=True)
    return render(request, 'plots/project_list.html', {'projects': projects})


@login_required(login_url='/accounts/')
def sitemap(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots = project.plots.all()
    is_agent = request.user.is_agent() or request.user.is_superuser
    stats = project.get_stats()
    plot_data = []
    for p in plots:
        plot_data.append({
            'id': p.id, 'number': p.plot_number, 'status': p.status,
            'color': p.get_status_color(), 'area': str(p.area),
            'price': str(p.price_per_sqyard), 'total_price': str(p.get_total_price()),
            'facing': p.get_facing_display() if p.facing else '',
            'dimensions': p.dimensions,
            'x': p.map_x, 'y': p.map_y, 'w': p.map_width, 'h': p.map_height,
            'shape': p.map_shape,
        })
    return render(request, 'plots/sitemap.html', {
        'project': project, 'plots': plots, 'is_agent': is_agent,
        'stats': stats, 'plot_data_json': json.dumps(plot_data),
    })


@login_required(login_url='/accounts/')
def plot_detail(request, plot_id):
    plot = get_object_or_404(Plot, id=plot_id)
    return render(request, 'plots/plot_detail.html', {'plot': plot})


@login_required(login_url='/accounts/')
def plot_detail_ajax(request, plot_id):
    plot = get_object_or_404(Plot, id=plot_id)
    is_agent = request.user.is_agent() or request.user.is_superuser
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
        return JsonResponse({'success': True, 'message': 'Enquiry submitted! We will contact you soon.'})
    return JsonResponse({'success': False})


def book_site_visit(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        SiteVisitRequest.objects.create(
            project=project,
            name=request.POST.get('name'),
            phone=request.POST.get('phone'),
            email=request.POST.get('email', ''),
            visit_date=request.POST.get('visit_date'),
            visit_time=request.POST.get('visit_time'),
            notes=request.POST.get('notes', ''),
        )
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True, 'message': 'Site visit booked!'})
        messages.success(request, 'Site visit booked! Our team will confirm shortly.')
        return redirect('plots:sitemap', project_id=project_id)
    return render(request, 'plots/book_visit.html', {'project': project})


@agent_required
def agent_dashboard(request):
    projects = Project.objects.filter(is_active=True)
    bookings = Booking.objects.select_related('plot','customer','agent').order_by('-booking_date')[:10]
    enquiries = PlotEnquiry.objects.filter(is_read=False).count()
    visits = SiteVisitRequest.objects.filter(status='pending').count()
    total_plots = Plot.objects.count()
    sold_plots = Plot.objects.filter(status__in=['sold','booked']).count()
    total_revenue = BookingPayment.objects.filter(status='confirmed').aggregate(t=Sum('amount'))['t'] or 0
    pending_comm = AgentCommission.objects.filter(status='pending').aggregate(t=Sum('commission_amount'))['t'] or 0
    overdue_rem = PaymentReminder.objects.filter(status='pending', due_date__lt=timezone.now().date()).count()
    return render(request, 'plots/agent_dashboard.html', {
        'projects': projects, 'bookings': bookings,
        'enquiries': enquiries, 'visits': visits,
        'total_plots': total_plots, 'sold_plots': sold_plots,
        'total_revenue': total_revenue, 'pending_comm': pending_comm,
        'overdue_rem': overdue_rem,
    })


@agent_required
def update_plot_status(request, plot_id):
    if request.method == 'POST':
        plot = get_object_or_404(Plot, id=plot_id)
        status = request.POST.get('status')
        hold_hours = request.POST.get('hold_hours')
        if status in dict(Plot.STATUS_CHOICES):
            plot.status = status
            if status == 'on_hold' and hold_hours:
                plot.hold_expiry = timezone.now() + timezone.timedelta(hours=int(hold_hours))
            else:
                plot.hold_expiry = None
            plot.save()
            return JsonResponse({
                'success': True, 'status': plot.status,
                'status_display': plot.get_status_display(),
                'color': plot.get_status_color(),
            })
    return JsonResponse({'success': False})


@agent_required
def booking_list(request):
    qs = Booking.objects.select_related('plot','plot__project','customer','agent').order_by('-booking_date')
    status_filter = request.GET.get('status', '')
    project_filter = request.GET.get('project', '')
    search = request.GET.get('q', '')
    if status_filter: qs = qs.filter(status=status_filter)
    if project_filter: qs = qs.filter(plot__project_id=project_filter)
    if search:
        qs = qs.filter(Q(booking_number__icontains=search) |
                       Q(customer__first_name__icontains=search) |
                       Q(plot__plot_number__icontains=search))
    projects = Project.objects.filter(is_active=True)
    return render(request, 'plots/booking_list.html', {
        'bookings': qs, 'projects': projects,
        'status_filter': status_filter, 'project_filter': project_filter, 'search': search,
    })


@agent_required
def booking_detail(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    payments = booking.payments.all().order_by('-payment_date')
    documents = booking.documents.all()
    reminders = booking.reminders.all()
    commissions = booking.commissions.all()
    milestones = []
    if booking.installment_plan:
        for m in booking.installment_plan.milestones.all():
            amount = booking.agreed_price * m.percentage / 100
            paid = payments.filter(milestone=m, status='confirmed').aggregate(t=Sum('amount'))['t'] or 0
            milestones.append({'milestone': m, 'amount': amount, 'paid': paid, 'balance': amount - paid})
    return render(request, 'plots/booking_detail.html', {
        'booking': booking, 'payments': payments, 'documents': documents,
        'reminders': reminders, 'commissions': commissions, 'milestones': milestones,
    })


@agent_required
def create_booking(request, plot_id=None):
    from accounts.models import CustomUser
    if request.method == 'POST':
        plot = get_object_or_404(Plot, id=request.POST.get('plot_id'))
        customer = get_object_or_404(CustomUser, id=request.POST.get('customer_id'))
        agent_id = request.POST.get('agent_id')
        agent = None
        if agent_id:
            try: agent = CustomUser.objects.get(id=agent_id)
            except: pass
        plan_id = request.POST.get('installment_plan_id')
        plan = None
        if plan_id:
            try: plan = InstallmentPlan.objects.get(id=plan_id)
            except: pass
        agreed_price = Decimal(request.POST.get('agreed_price') or str(plot.get_total_price()))
        token_amount = Decimal(request.POST.get('token_amount') or '0')
        discount = Decimal(request.POST.get('discount') or '0')
        other_charges = Decimal(request.POST.get('other_charges') or '0')
        booking = Booking.objects.create(
            plot=plot, customer=customer, agent=agent, installment_plan=plan,
            status='token' if token_amount > 0 else 'enquiry',
            agreed_price=agreed_price, token_amount=token_amount,
            discount=discount, other_charges=other_charges,
            notes=request.POST.get('notes', ''),
        )
        if token_amount > 0:
            BookingPayment.objects.create(
                booking=booking, payment_type='token', amount=token_amount,
                payment_mode=request.POST.get('payment_mode', 'cash'),
                status='confirmed', payment_date=timezone.now().date(),
                notes='Initial token payment', created_by=request.user,
            )
        plot.status = 'booked'; plot.save()
        comm_pct = Decimal(request.POST.get('commission_pct') or '0')
        if agent and comm_pct > 0:
            AgentCommission.objects.create(
                booking=booking, agent=agent, commission_pct=comm_pct,
                commission_amount=agreed_price * comm_pct / 100,
            )
        messages.success(request, f'Booking {booking.booking_number} created!')
        return redirect('plots:booking_detail', booking_id=booking.id)
    from accounts.models import CustomUser
    customers = CustomUser.objects.filter(role='user').order_by('first_name')
    agents = CustomUser.objects.filter(role='agent').order_by('first_name')
    plot = get_object_or_404(Plot, id=plot_id) if plot_id else None
    plans = InstallmentPlan.objects.filter(project=plot.project) if plot else InstallmentPlan.objects.all()
    plots = Plot.objects.filter(status='available').select_related('project')
    return render(request, 'plots/create_booking.html', {
        'plot': plot, 'plots': plots, 'customers': customers, 'agents': agents, 'plans': plans,
    })


@agent_required
def add_payment(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        payment = BookingPayment(
            booking=booking,
            payment_type=request.POST.get('payment_type', 'installment'),
            amount=Decimal(request.POST.get('amount', 0)),
            payment_mode=request.POST.get('payment_mode', 'cash'),
            status='confirmed',
            transaction_ref=request.POST.get('transaction_ref', ''),
            payment_date=request.POST.get('payment_date', timezone.now().date()),
            notes=request.POST.get('notes', ''),
            created_by=request.user,
        )
        if 'receipt' in request.FILES:
            payment.receipt = request.FILES['receipt']
        payment.save()
        if booking.balance_due() <= 0:
            booking.status = 'confirmed'; booking.save()
        messages.success(request, f'Payment of ₹{payment.amount} recorded.')
    return redirect('plots:booking_detail', booking_id=booking_id)


@agent_required
def add_document(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST' and 'file' in request.FILES:
        BookingDocument.objects.create(
            booking=booking, doc_type=request.POST.get('doc_type', 'other'),
            title=request.POST.get('title', 'Document'),
            file=request.FILES['file'], uploaded_by=request.user,
        )
        messages.success(request, 'Document uploaded.')
    return redirect('plots:booking_detail', booking_id=booking_id)


@agent_required
def add_reminder(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        PaymentReminder.objects.create(
            booking=booking, title=request.POST.get('title', ''),
            amount=Decimal(request.POST.get('amount', 0)),
            due_date=request.POST.get('due_date'), notes=request.POST.get('notes', ''),
        )
        messages.success(request, 'Reminder set.')
    return redirect('plots:booking_detail', booking_id=booking_id)


@agent_required
def manage_commission(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        comm_id = request.POST.get('commission_id')
        action = request.POST.get('action')
        if comm_id:
            comm = get_object_or_404(AgentCommission, id=comm_id)
            if action == 'approve':
                comm.status = 'approved'; comm.approved_by = request.user; comm.save()
            elif action == 'pay':
                comm.status = 'paid'; comm.paid_date = timezone.now().date()
                if 'payment_proof' in request.FILES:
                    comm.payment_proof = request.FILES['payment_proof']
                comm.save()
    return redirect('plots:booking_detail', booking_id=booking_id)


@agent_required
def analytics(request):
    from django.db.models.functions import TruncMonth
    project_id = request.GET.get('project')
    plots_qs = Plot.objects.all()
    bookings_qs = Booking.objects.all()
    payments_qs = BookingPayment.objects.filter(status='confirmed')
    if project_id:
        plots_qs = plots_qs.filter(project_id=project_id)
        bookings_qs = bookings_qs.filter(plot__project_id=project_id)
        payments_qs = payments_qs.filter(booking__plot__project_id=project_id)
    total_plots = plots_qs.count()
    sold_plots = plots_qs.filter(status__in=['sold','booked','registered']).count()
    available_plots = plots_qs.filter(status='available').count()
    total_revenue = payments_qs.aggregate(t=Sum('amount'))['t'] or 0
    total_bookings = bookings_qs.count()
    pending_comm = AgentCommission.objects.filter(status__in=['pending','approved']).aggregate(t=Sum('commission_amount'))['t'] or 0
    monthly = (payments_qs.annotate(month=TruncMonth('payment_date'))
               .values('month').annotate(total=Sum('amount')).order_by('month'))
    monthly_labels = [m['month'].strftime('%b %Y') for m in monthly]
    monthly_data = [float(m['total']) for m in monthly]
    status_data = {label: plots_qs.filter(status=s).count() for s, label in Plot.STATUS_CHOICES}
    top_agents = (bookings_qs.filter(agent__isnull=False)
                  .values('agent__first_name','agent__last_name','agent__username')
                  .annotate(count=Count('id'), revenue=Sum('agreed_price'))
                  .order_by('-count')[:5])
    projects = Project.objects.filter(is_active=True)
    return render(request, 'plots/analytics.html', {
        'projects': projects, 'selected_project': project_id,
        'total_plots': total_plots, 'sold_plots': sold_plots,
        'available_plots': available_plots, 'total_revenue': total_revenue,
        'total_bookings': total_bookings, 'pending_comm': pending_comm,
        'monthly_labels': json.dumps(monthly_labels),
        'monthly_data': json.dumps(monthly_data),
        'status_data': json.dumps(status_data),
        'top_agents': top_agents,
    })


@agent_required
def site_visits(request):
    visits = SiteVisitRequest.objects.select_related('project','assigned_to').order_by('-created_at')
    status_f = request.GET.get('status', '')
    if status_f: visits = visits.filter(status=status_f)
    if request.method == 'POST':
        visit = get_object_or_404(SiteVisitRequest, id=request.POST.get('visit_id'))
        action = request.POST.get('action')
        if action in ['confirmed','completed','cancelled']:
            visit.status = action; visit.assigned_to = request.user; visit.save()
        return redirect('plots:site_visits')
    return render(request, 'plots/site_visits.html', {'visits': visits, 'status_filter': status_f})


@agent_required
def enquiries_list(request):
    enquiries = PlotEnquiry.objects.select_related('plot','plot__project').order_by('-created_at')
    PlotEnquiry.objects.filter(is_read=False).update(is_read=True)
    return render(request, 'plots/enquiries.html', {'enquiries': enquiries})


@agent_required
def add_plot(request, project_id):
    from .forms import PlotForm
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        form = PlotForm(request.POST)
        if form.is_valid():
            plot = form.save(commit=False)
            plot.project = project; plot.save()
            messages.success(request, f'Plot {plot.plot_number} added.')
            return redirect('plots:sitemap', project_id=project_id)
    else:
        form = PlotForm()
    return render(request, 'plots/add_plot.html', {'form': form, 'project': project})


@agent_required
def edit_plot(request, plot_id):
    from .forms import PlotForm
    plot = get_object_or_404(Plot, id=plot_id)
    if request.method == 'POST':
        form = PlotForm(request.POST, instance=plot)
        if form.is_valid():
            form.save()
            messages.success(request, f'Plot {plot.plot_number} updated.')
            return redirect('plots:sitemap', project_id=plot.project_id)
    else:
        form = PlotForm(instance=plot)
    return render(request, 'plots/edit_plot.html', {'form': form, 'plot': plot})


@login_required(login_url='/accounts/')
def customer_portal(request):
    bookings = Booking.objects.filter(customer=request.user).select_related(
        'plot','plot__project').prefetch_related('payments','documents','reminders').order_by('-booking_date')
    return render(request, 'plots/customer_portal.html', {'bookings': bookings})


@login_required(login_url='/accounts/')
def customer_booking_detail(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, customer=request.user)
    payments = booking.payments.filter(status='confirmed').order_by('-payment_date')
    documents = booking.documents.all()
    reminders = booking.reminders.filter(status='pending').order_by('due_date')
    return render(request, 'plots/customer_booking_detail.html', {
        'booking': booking, 'payments': payments,
        'documents': documents, 'reminders': reminders,
    })


@agent_required
def map_editor(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots = project.plots.all().order_by('plot_number')
    plot_data = [{'id': p.id, 'number': p.plot_number, 'status': p.status,
                  'color': p.get_status_color(), 'x': p.map_x, 'y': p.map_y,
                  'w': p.map_width, 'h': p.map_height, 'shape': p.map_shape} for p in plots]
    return render(request, 'plots/map_editor.html', {
        'project': project, 'plots': plots, 'plot_data_json': json.dumps(plot_data),
    })


@agent_required
def save_plot_position(request, plot_id):
    if request.method == 'POST':
        plot = get_object_or_404(Plot, id=plot_id)
        try:
            data = json.loads(request.body)
            plot.map_shape = data.get('shape','').strip()
            plot.map_x = int(data.get('x',0)); plot.map_y = int(data.get('y',0))
            plot.map_width = int(data.get('w',60)); plot.map_height = int(data.get('h',50))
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
                        area=data.get('default_area',200), price_per_sqyard=data.get('default_price',2500),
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
            sx,sy = int(data.get('start_x',40)), int(data.get('start_y',70))
            pw,ph = int(data.get('plot_w',80)), int(data.get('plot_h',60))
            gx,gy = int(data.get('gap_x',8)), int(data.get('gap_y',8))
            cols = int(data.get('cols',8))
            road_row = int(data.get('road_after_row',-1)); road_h = int(data.get('road_h',40))
            for i,plot in enumerate(plots):
                row,col = i//cols, i%cols
                x = sx+col*(pw+gx); y = sy+row*(ph+gy)
                if road_row >= 0 and row >= road_row: y += road_h
                plot.map_x=x; plot.map_y=y; plot.map_width=pw; plot.map_height=ph; plot.map_shape=''; plot.save()
            return JsonResponse({'success': True, 'updated': len(plots)})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    plot_data = [{'id':p.id,'number':p.plot_number,'x':p.map_x,'y':p.map_y,'w':p.map_width,'h':p.map_height,'shape':p.map_shape,'color':p.get_status_color()} for p in plots]
    return render(request, 'plots/auto_grid.html', {'project':project,'plots':plots,'plot_data_json':json.dumps(plot_data),'total':len(plots)})


@agent_required
def import_coordinates(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots = project.plots.all().order_by('plot_number')
    if request.method == 'POST':
        try:
            data = json.loads(request.body); coords = data.get('coordinates',[]); updated=0; errors=[]
            for item in coords:
                plot_num = str(item.get('plot', item.get('number',''))).strip()
                if not plot_num: continue
                try:
                    p = Plot.objects.get(project=project, plot_number=plot_num)
                    p.map_x=int(item.get('x',0)); p.map_y=int(item.get('y',0))
                    p.map_width=int(item.get('w',item.get('width',80))); p.map_height=int(item.get('h',item.get('height',60)))
                    p.map_shape=item.get('shape',item.get('points','')); p.save(); updated+=1
                except Plot.DoesNotExist:
                    errors.append(f"Plot '{plot_num}' not found")
            return JsonResponse({'success': True, 'updated': updated, 'errors': errors})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    export = [{'plot':p.plot_number,'x':p.map_x,'y':p.map_y,'w':p.map_width,'h':p.map_height,'shape':p.map_shape} for p in plots]
    return render(request, 'plots/import_coords.html', {'project':project,'plots':plots,'export_json':json.dumps(export,indent=2)})


@agent_required
def grid_mapper(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    plots = project.plots.all().order_by('plot_number')
    plot_data = [{'id':p.id,'number':p.plot_number,'status':p.status,'color':p.get_status_color(),'x':p.map_x,'y':p.map_y,'w':p.map_width,'h':p.map_height,'shape':p.map_shape} for p in plots]
    return render(request, 'plots/grid_mapper.html', {'project':project,'plots':plots,'plot_data_json':json.dumps(plot_data)})
