"""
Management command to seed demo data for Muabra Realty.
Run with: python manage.py seed_demo
"""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from plots.models import Project, Plot, PlotCategory
import random

User = get_user_model()


class Command(BaseCommand):
    help = 'Seed demo data: users, project, and plots with site map positions'

    def handle(self, *args, **options):
        self.stdout.write('🌱 Seeding Muabra Realty demo data...\n')

        # ── USERS ──────────────────────────────────────────────────────────
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin', 'admin@muabra.com', 'admin123', role='agent')
            self.stdout.write('  ✅ Superuser: admin / admin123')

        if not User.objects.filter(username='agent1').exists():
            User.objects.create_user('agent1', 'agent1@muabra.com', 'agent123', role='agent',
                                     first_name='Ravi', last_name='Kumar', phone='9876543210')
            self.stdout.write('  ✅ Agent: agent1 / agent123')

        if not User.objects.filter(username='customer1').exists():
            User.objects.create_user('customer1', 'cust@muabra.com', 'cust123', role='user',
                                     first_name='Arjun', last_name='Sharma', phone='9876000001')
            self.stdout.write('  ✅ Customer: customer1 / cust123')

        # ── CATEGORIES ────────────────────────────────────────────────────
        cat_data = [
            ('Residential', '#3498db'),
            ('Commercial', '#e67e22'),
            ('Corner Plot', '#9b59b6'),
            ('East Facing', '#1abc9c'),
        ]
        cats = {}
        for name, color in cat_data:
            c, _ = PlotCategory.objects.get_or_create(name=name, defaults={'color': color})
            cats[name] = c
        self.stdout.write('  ✅ Plot categories created')

        # ── PROJECT ───────────────────────────────────────────────────────
        project, created = Project.objects.get_or_create(
            name='Muabra Green Valley Phase 1',
            defaults={
                'description': 'Premium residential layout with world-class amenities, wide roads, parks, and 24/7 security.',
                'location': 'Outer Ring Road, Hyderabad, Telangana',
                'total_area': 12500,
                'map_width': 1100,
                'map_height': 750,
                'is_active': True,
            }
        )
        if created:
            self.stdout.write('  ✅ Project created: Muabra Green Valley Phase 1')
        else:
            self.stdout.write('  ℹ️  Project already exists')

        if Plot.objects.filter(project=project).exists():
            self.stdout.write('  ℹ️  Plots already exist, skipping plot creation')
            self.print_summary()
            return

        # ── PLOTS LAYOUT ─────────────────────────────────────────────────
        # Layout: 6 rows x 8 cols = 48 plots
        # Each plot: 80x60px with 8px gap
        # Roads: horizontal at y=20(30px) and y=380(30px), vertical at x=20(20px) and x=700(20px)
        # Start after top road: y=60
        PLOT_W, PLOT_H = 80, 60
        GAP = 8
        START_X, START_Y = 40, 70
        plots_created = 0

        statuses = ['available'] * 25 + ['booked'] * 10 + ['sold'] * 8 + ['reserved'] * 5
        random.shuffle(statuses)

        facings = ['east', 'west', 'north', 'south', 'north_east', 'north_west']
        areas = [200, 220, 240, 250, 300, 180, 160, 270]
        prices = [2500, 2800, 3000, 3200, 2600]

        plot_idx = 0
        rows = 6
        cols = 8
        for row in range(rows):
            for col in range(cols):
                if plot_idx >= len(statuses):
                    break
                # Add road gap in the middle (after col 3)
                col_offset = 0 if col < 4 else (20 + GAP)
                x = START_X + col * (PLOT_W + GAP) + col_offset
                y = START_Y + row * (PLOT_H + GAP)
                # Add road gap after row 2
                if row >= 3:
                    y += 40  # road

                plot_num = f"{(row * cols + col + 1):03d}"
                area = random.choice(areas)
                price = random.choice(prices)
                cat_list = list(cats.values())
                # Corner plots
                is_corner = (row == 0 or row == rows - 1) and (col == 0 or col == cols - 1)
                category = cats['Corner Plot'] if is_corner else random.choice(cat_list[:2])

                Plot.objects.create(
                    project=project,
                    plot_number=plot_num,
                    status=statuses[plot_idx],
                    area=area,
                    price_per_sqyard=price,
                    facing=random.choice(facings),
                    dimensions=f"{random.choice([20,25,30])}x{random.choice([30,35,40])}",
                    road_width=random.choice([20, 30, 40, 60]),
                    category=category,
                    description=f"Premium {'corner ' if is_corner else ''}plot in sector {row+1}.",
                    map_x=x,
                    map_y=y,
                    map_width=PLOT_W,
                    map_height=PLOT_H,
                )
                plot_idx += 1

        self.stdout.write(f'  ✅ {plot_idx} plots created with map positions')
        self.print_summary()

    def print_summary(self):
        self.stdout.write('\n' + '='*50)
        self.stdout.write('🏠 MUABRA REALTY - DEMO SETUP COMPLETE')
        self.stdout.write('='*50)
        self.stdout.write('Login URLs:')
        self.stdout.write('  🌐 http://127.0.0.1:8000/')
        self.stdout.write('  👤 Customer Login: customer1 / cust123')
        self.stdout.write('  🕵️  Agent Login:    agent1 / agent123')
        self.stdout.write('  🔧 Admin Panel:    admin / admin123')
        self.stdout.write('='*50 + '\n')
