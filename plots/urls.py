from django.urls import path
from . import views

app_name = 'plots'

urlpatterns = [
    path('', views.sitemap_list, name='sitemap'),
    path('project/<int:project_id>/', views.sitemap, name='sitemap'),
    path('plot/<int:plot_id>/', views.plot_detail, name='plot_detail'),
    path('plot/<int:plot_id>/ajax/', views.plot_detail_ajax, name='plot_ajax'),
    path('plot/<int:plot_id>/enquiry/', views.submit_enquiry, name='submit_enquiry'),
    path('project/<int:project_id>/site-visit/', views.book_site_visit, name='book_site_visit'),
    path('project/<int:project_id>/towers/', views.apartment_towers, name='apartment_towers'),
    path('tower/<int:tower_id>/', views.tower_floor_plan, name='tower_floor_plan'),
    path('tower/<int:tower_id>/floor/<int:floor>/', views.tower_floor_plan, name='tower_floor'),
    path('unit/<int:unit_id>/ajax/', views.unit_detail_ajax, name='unit_ajax'),
    path('block/<int:block_id>/status/', views.block_status_api, name='block_status_api'),
    path('my-bookings/', views.customer_portal, name='customer_portal'),
    path('my-bookings/<int:booking_id>/', views.customer_booking_detail, name='customer_booking_detail'),
    path('agent/dashboard/', views.agent_dashboard, name='agent_dashboard'),
    path('agent/bookings/', views.booking_list, name='booking_list'),
    path('agent/bookings/<int:booking_id>/', views.booking_detail, name='booking_detail'),
    path('agent/bookings/<int:booking_id>/add-payment/', views.add_payment, name='add_payment'),
    path('agent/bookings/<int:booking_id>/add-reminder/', views.add_reminder, name='add_reminder'),
    path('agent/bookings/<int:booking_id>/add-commission/', views.add_commission, name='add_commission'),
    path('agent/bookings/<int:booking_id>/add-document/', views.add_document, name='add_document'),
    path('agent/plot/<int:plot_id>/status/', views.update_plot_status, name='update_plot_status'),
    path('agent/plot/<int:plot_id>/book/', views.create_booking, name='create_booking'),
    path('agent/project/<int:project_id>/add-plot/', views.add_plot, name='add_plot'),
    path('agent/plot/<int:plot_id>/edit/', views.edit_plot, name='edit_plot'),
    path('agent/enquiries/', views.enquiries_list, name='enquiries'),
    path('agent/plot/<int:plot_id>/block/', views.block_plot, name='block_plot'),
    path('agent/unit/<int:unit_id>/block/', views.block_unit, name='block_unit'),
    path('agent/block/<int:block_id>/release/', views.release_block, name='release_block'),
    path('agent/blocks/', views.blocks_dashboard, name='blocks_dashboard'),
    path('agent/project/<int:project_id>/add-tower/', views.add_tower, name='add_tower'),
    path('agent/commissions/', views.commission_dashboard, name='commission_dashboard'),
    path('agent/commission/<int:commission_id>/status/', views.update_commission_status, name='update_commission_status'),
    path('agent/site-visits/', views.site_visits, name='site_visits'),
    path('agent/site-visits-dashboard/', views.site_visits_dashboard, name='site_visits_dashboard'),
    path('agent/site-visit/<int:visit_id>/update/', views.update_site_visit, name='update_site_visit'),
    path('agent/reminders/', views.reminders_dashboard, name='reminders_dashboard'),
    path('agent/reminder/<int:reminder_id>/status/', views.update_reminder_status, name='update_reminder_status'),
    path('agent/payment/<int:payment_id>/receipt/', views.payment_receipt, name='payment_receipt'),
    path('agent/project/<int:project_id>/map-editor/', views.map_editor, name='map_editor'),
    path('agent/plot/<int:plot_id>/save-position/', views.save_plot_position, name='save_position'),
    path('agent/project/<int:project_id>/bulk-create/', views.bulk_create_plots, name='bulk_create'),
    path('agent/project/<int:project_id>/auto-grid/', views.auto_grid_positions, name='auto_grid'),
    path('agent/project/<int:project_id>/import-coords/', views.import_coordinates, name='import_coords'),
    path('agent/project/<int:project_id>/grid-mapper/', views.grid_mapper, name='grid_mapper'),
    path('compare/', views.compare_plots, name='compare_plots'),
    path('emi-calculator/', views.emi_calculator, name='emi_calculator'),

    # ── ADVANCED ──────────────────────────────────────────
    path('agent/analytics/advanced/', views.advanced_analytics, name='advanced_analytics'),
    path('agent/booking/<int:booking_id>/emi/', views.emi_schedule, name='emi_schedule'),
    path('agent/booking/<int:booking_id>/emi/generate/', views.generate_emi_schedule, name='generate_emi'),
    path('agent/payment/<int:schedule_id>/record/', views.record_emi_payment, name='record_emi_payment'),
    path('agent/leads/scoring/', views.lead_scoring_dashboard, name='lead_scoring'),
    path('agent/documents/', views.document_manager, name='document_manager'),
    path('agent/booking/<int:booking_id>/documents/', views.document_manager, name='booking_documents'),
    path('agent/export/bookings/excel/', views.export_bookings_excel, name='export_bookings'),
    path('agent/export/enquiries/excel/', views.export_enquiries_excel, name='export_enquiries'),
    path('agent/referrals/', views.referral_manager, name='referral_manager'),
    path('agent/performance/', views.agent_performance, name='agent_performance'),
    path('api/overdue-payments/', views.overdue_payments_api, name='overdue_payments_api'),
    path('agent/search/', views.global_search, name='global_search'),

    # ── CONTACT & LEADS ───────────────────────────────────
    path('contact/submit/', views.submit_contact_form, name='submit_contact'),
    path('agent/leads/', views.sales_leads_dashboard, name='sales_leads'),
    path('agent/leads/add/', views.add_lead_manually, name='add_lead'),
    path('agent/leads/<int:lead_id>/update/', views.update_lead_status, name='update_lead'),
    path('agent/leads/<int:lead_id>/called/', views.mark_lead_called, name='mark_called'),

    # ══════════════════════════════════════════════════════
    # ✅ PAYMENT TRACKING — FIXED!
    # ══════════════════════════════════════════════════════
    path('agent/payments/', views.payment_tracking, name='payment_tracking'),
    path('agent/payments/record/', views.record_payment, name='record_payment'),
    path('agent/payments/<int:payment_id>/remind/', views.send_payment_reminder, name='payment_remind'),

    # ── PHONEPE GATEWAY ───────────────────────────────────
    path('agent/payments/<int:schedule_id>/phonepe/', views.phonepe_initiate, name='phonepe_pay'),
    path('agent/payments/booking/<int:booking_id>/phonepe/', views.phonepe_pay_booking, name='phonepe_pay_booking'),
    path('payments/phonepe/callback/', views.phonepe_callback, name='phonepe_callback'),
    path('payments/phonepe/status/<str:merchant_order_id>/', views.phonepe_status, name='phonepe_status'),
    path('payments/success/<str:payment_id>/', views.payment_success, name='payment_success'),
]


























