# 🏠 Muabra Realty – Real Estate Plot Booking System

A full-featured Django real estate booking website with **interactive SVG site maps**, dual login (Customer/Agent), real-time plot availability management, and enquiry tracking.

---

## 📁 Folder Structure

```
muabra/
├── manage.py
├── requirements.txt
├── db.sqlite3               # auto-created
│
├── muabra/                  # Django project config
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── accounts/                # Custom auth app
│   ├── models.py            # CustomUser (role: user / agent)
│   ├── views.py             # login_choice, user_login, agent_login, register
│   ├── forms.py
│   ├── admin.py
│   └── urls.py
│
├── plots/                   # Core real estate app
│   ├── models.py            # Project, Plot, PlotCategory, Booking, PlotEnquiry
│   ├── views.py             # sitemap, plot detail, agent controls
│   ├── forms.py
│   ├── admin.py
│   ├── urls.py
│   └── management/
│       └── commands/
│           └── seed_demo.py # python manage.py seed_demo
│
├── templates/
│   ├── base.html            # Navbar, toast messages, footer
│   ├── accounts/
│   │   ├── login_choice.html   # Landing: Choose Customer or Agent login
│   │   ├── user_login.html
│   │   ├── agent_login.html
│   │   └── register.html
│   └── plots/
│       ├── project_list.html   # Project cards with stats
│       ├── sitemap.html        # ⭐ MAIN: Interactive SVG site map
│       ├── agent_dashboard.html
│       ├── add_plot.html
│       ├── edit_plot.html
│       ├── create_booking.html
│       └── enquiries.html
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
└── media/                   # Uploaded files
    ├── project_maps/
    └── profiles/
```

---

## 🚀 Quick Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

### 3. Seed Demo Data (plots + users)
```bash
python manage.py seed_demo
```

### 4. Start Server
```bash
python manage.py runserver
```

Visit: **http://127.0.0.1:8000/**

---

## 👤 Demo Accounts

| Role | Username | Password | Access |
|------|----------|----------|--------|
| Admin/Agent | `admin` | `admin123` | Full access + Django admin |
| Agent | `agent1` | `agent123` | Dashboard, status updates, bookings |
| Customer | `customer1` | `cust123` | View site map + enquiries |

---

## ✨ Features

### 🗺️ Interactive Site Map
- Visual SVG-based plot grid — click any plot to see details
- Real-time color coding by status (Green=Available, Orange=Booked, Red=Sold, Purple=Reserved)
- Filter by status (clickable legend)
- Search by plot number
- Zoom in/out controls
- Plot list sidebar with live sync to map
- North arrow indicator

### 🔐 Dual Login System
- **Login Choice Page** — Beautiful landing to choose Customer or Agent portal
- **Customer Login** — View site map, submit enquiries
- **Agent Login** — Manage plots, update statuses, create bookings, view enquiries

### 📋 Agent Controls (on site map)
- Click any plot → see agent panel with status update buttons
- Update status directly from the map modal (no page reload)
- Quick links to Edit Plot / Create Booking
- Agent Dashboard with stats, recent bookings, unread enquiries

### 🏗️ Plot Management
- Custom map positions (x, y, width, height in pixels)
- Support for **irregular polygon shapes** via SVG points
- Categories with custom colors
- Facing direction, road width, dimensions, floor
- Price per sq.yard + auto total price calculation

### 📞 Enquiry System
- Customers submit enquiries directly from the site map modal
- Agent receives all enquiries in one view
- Unread badge notification on navbar

---

## 🗺️ How to Set Up Your Site Map

### Option A: Grid Layout (Default / Demo)
The `seed_demo` command auto-generates a 6×8 plot grid with proper spacing. Each plot gets:
- **x, y**: pixel position on the SVG canvas
- **width, height**: pixel size (default 80×60)

### Option B: Custom Layout
After creating a project in Django Admin (`/admin/plots/project/add/`):
1. Set **Map Width** and **Map Height** (canvas size in pixels)
2. Add plots via **Agent → Add Plot** button on the site map page
3. Set `map_x`, `map_y`, `map_width`, `map_height` for each plot's position
4. For irregular plots, use **Map Shape Points** (SVG polygon format):
   ```
   100,200 160,200 180,250 80,250
   ```

### Option C: Upload Background Map Image
- Go to Django Admin → Projects → Edit project
- Upload a site layout image as **Map Image**
- Overlay plots on top by matching pixel coordinates

---

## 🔧 Adding a New Project

1. Go to `/admin/plots/project/add/`
2. Fill in name, location, total area, map dimensions
3. Optionally upload a site map image
4. Add plots via admin or the **+ Add Plot** button on the site map page

---

## 📱 URLs Reference

| URL | Description |
|-----|-------------|
| `/` | → redirects to `/plots/` |
| `/accounts/` | Login choice (Customer / Agent) |
| `/accounts/login/` | Customer login |
| `/accounts/agent/login/` | Agent login |
| `/accounts/register/` | Customer registration |
| `/plots/` | Projects listing |
| `/plots/project/<id>/` | Interactive site map |
| `/plots/plot/<id>/ajax/` | Plot detail JSON (for modal) |
| `/plots/agent/dashboard/` | Agent dashboard |
| `/plots/agent/enquiries/` | All enquiries |
| `/admin/` | Django admin panel |

---

## 🎨 Customization

- **Colors**: Edit CSS variables in `base.html` (`--primary`, `--accent`, `--dark`)
- **Plot status colors**: Edit `get_status_color()` in `plots/models.py`
- **Map size**: Set `map_width`/`map_height` on each Project model
- **Currency**: Change `₹` to your currency symbol in `sitemap.html`
