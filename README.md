# Artisan Marketplace

A Django web application connecting local artisans with customers. Artisans can register with a craft profile, list handcrafted products, and manage fulfillment status on incoming orders, while customers can browse products, manage a shopping cart, check out, and view order history.

## Features

- **Role-based accounts (`accounts`)**: Custom `User` model supporting `CUSTOMER` and `ARTISAN` roles, registration flows for both roles, authentication, and role-specific dashboards.
- **Artisan profiles (`artisans`)**: Stores location, specialization, biography, experience, optional profile image, and admin-managed verification status (`PENDING`, `APPROVED`, `REJECTED`).
- **Catalog & browsing (`products`)**: Categories and products with pricing, stock quantities, images, and approval status (`PENDING`, `APPROVED`, `REJECTED`). Supports product listing and detail pages.
- **Cart & order management (`orders`)**: Per-user persistent shopping cart (`add`, `update`, `remove`), checkout with shipping details, customer order history, and an artisan order-management view to update individual item fulfillment status (`PENDING`, `PROCESSING`, `SHIPPED`, `DELIVERED`).
- **Storefront (`core`)**: Landing/home page.
- **Admin panel**: Django admin interface for managing users, artisans, categories, products, carts, and orders.

## Tech Stack

- **Backend**: Django 6.1.4
- **Database**: PostgreSQL (`psycopg` 3.3.11)
- **Media handling**: Pillow 13.0.0
- **Frontend**: Django templates & static CSS

## Project Structure

```text
artisan-marketplace/
├── accounts/      # Custom user model, auth, registration, dashboards
├── artisans/      # Artisan profile model and verification status
├── config/        # Django settings, root URLs, WSGI/ASGI
├── core/          # Home page
├── orders/        # Cart, checkout, customer orders, artisan fulfillment
├── products/      # Categories, products, listing and detail views
├── static/        # CSS assets
├── templates/     # HTML templates
├── .env.example   # Environment variable template
├── manage.py
└── requirements.txt
```

## Getting Started

### Prerequisites

- Python 3.12+
- PostgreSQL

### Setup

1. **Clone the repository**

   ```powershell
   git clone <your-repo-url>
   cd artisan-marketplace
   ```

2. **Create and activate a virtual environment**

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1   # Windows PowerShell
   # source .venv/bin/activate    # macOS / Linux
   ```

3. **Install dependencies**

   ```powershell
   pip install -r requirements.txt
   ```

4. **Configure environment variables**

   Copy `.env.example` to `.env` and fill in your values:

   ```powershell
   Copy-Item .env.example .env    # Windows PowerShell
   # cp .env.example .env         # macOS / Linux
   ```

   > If a value (such as `DB_PASSWORD`) contains `#` or spaces, wrap it in quotes: `DB_PASSWORD="your#password"`.

5. **Create the PostgreSQL database**

   Ensure PostgreSQL is running and create the database matching `DB_NAME` in `.env` (default: `artisan_marketplace`):

   ```sql
   CREATE DATABASE artisan_marketplace;
   ```

6. **Run migrations and create a superuser**

   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

7. **Start the development server**

   ```powershell
   python manage.py runserver
   ```

   Visit `http://127.0.0.1:8000/` for the storefront or `http://127.0.0.1:8000/admin/` for the admin panel.

## Environment Variables

Loaded automatically from `.env` by `config/settings.py` (using Python's standard library — no extra package required). Existing system environment variables take precedence.

| Variable | Description | Example |
| --- | --- | --- |
| `SECRET_KEY` | Django secret key (required) | `your-django-secret-key` |
| `DEBUG` | Enable debug mode (`True`/`False`) | `True` |
| `ALLOWED_HOSTS` | Comma-separated allowed hosts | `localhost,127.0.0.1` |
| `DB_ENGINE` | Django database engine | `django.db.backends.postgresql` |
| `DB_NAME` | Database name | `artisan_marketplace` |
| `DB_USER` | Database user | `postgres` |
| `DB_PASSWORD` | Database password | `your-database-password` |
| `DB_HOST` | Database host | `localhost` |
| `DB_PORT` | Database port | `5432` |

## Key Routes

| Path | Description |
| --- | --- |
| `/` | Home page |
| `/admin/` | Django admin |
| `/accounts/register/customer/` | Customer registration |
| `/accounts/register/artisan/` | Artisan registration |
| `/accounts/login/` | Login |
| `/accounts/logout/` | Logout |
| `/accounts/dashboard/` | Role-based dashboard |
| `/products/` | Product listing |
| `/products/<id>/` | Product detail |
| `/cart/` | Shopping cart |
| `/cart/checkout/` | Checkout |
| `/cart/history/` | Customer order history |
| `/cart/artisan-orders/` | Artisan incoming orders |

## Production Notes

- Never commit `.env` (it is already excluded via `.gitignore`).
- Generate a strong, unique `SECRET_KEY` and set `DEBUG=False` in production.
- Configure `ALLOWED_HOSTS` with your production domain(s) and serve static/media files appropriately.
