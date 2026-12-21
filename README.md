# VYRO — Discover • Review • Choose

**VYRO** is an Amazon India affiliate product discovery and review platform built with Python Flask, SQLAlchemy, MySQL, and a custom Dark Navy & Neon Cyan design system.

**Creator:** Jeevanandhan S  
**Affiliate Tracking ID:** `jeevanandh0a2-21`
**Developer:** Ajithkumar k

---

## Core Architecture

- **Backend:** Python 3.11+, Flask, Blueprints (`main`, `products`, `admin`), Flask-SQLAlchemy, Flask-Login, Flask-WTF (CSRF), Flask-Migrate (Alembic), Werkzeug password hashing.
- **Database:** MySQL 8+ (`PyMySQL` + `cryptography`), normalized schema (`users`, `categories`, `products`, `product_images`, `youtube_videos`, `contact_messages`).
- **Amazon Integration:**
  - Validates Amazon India URLs (`amazon.in` / `amzn.in`), matches 10-character ASINs, and preserves `tag=jeevanandh0a2-21`.
  - Includes an AWS SigV4 signed **Amazon PA-API 5.0** client (`app/services/amazon_paapi.py`) driven purely by environment variables.
  - When PA-API credentials are absent, VYRO never scrapes Amazon, never fabricates INR prices, and never generates fake product images. Unverified prices show **"Check Live Price on Amazon"**.
- **Security:** CSRF tokens on all POST forms, Werkzeug hashed passwords, strong session protection, safe Pillow-verified image uploads, parameterized SQLAlchemy queries, and security response headers.

---

## Local Setup & MySQL Database Initialization

### 1. Create Virtual Environment & Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your real credentials (never commit `.env`):
```powershell
Copy-Item .env.example .env
```

### 3. Create MySQL Database & User
Connect to MySQL 8 as `root` and run:
```sql
CREATE DATABASE vyro_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'vyro_user'@'localhost' IDENTIFIED BY 'REPLACE_WITH_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON vyro_db.* TO 'vyro_user'@'localhost';
FLUSH PRIVILEGES;
```

### 4. Apply Migrations & Seed Initial Data
```powershell
$env:FLASK_APP = "wsgi.py"
.\.venv\Scripts\python.exe -m flask db upgrade
.\.venv\Scripts\python.exe -m flask seed-initial
.\.venv\Scripts\python.exe -m flask create-admins
```
> `create-admins` provisions both administrator accounts (`jeevanandhan` and `haridharan`) securely via interactive prompt or `VYRO_ADMIN_JEEVANANDHAN_PASSWORD` / `VYRO_ADMIN_HARIDHARAN_PASSWORD` environment variables.

### 5. Run the Application
```powershell
.\.venv\Scripts\python.exe -m flask run
```
Visit `http://127.0.0.1:5000` (Admin portal: `/admin/login`).

---

## Running Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Free Hosting & Deployment Notes

Ready for **Render**, **Railway**, **Koyeb**, or **PythonAnywhere** (using `Procfile` / `render.yaml` + `wsgi.py`):
- **Database Hosting:** Use a free-tier MySQL provider (e.g., Aiven for MySQL Free Tier, TiDB Cloud Serverless, or Railway MySQL) and set `DATABASE_URL` (`mysql+pymysql://...`).
- **Ephemeral Filesystem Limitation:** Free PaaS dynos (like Render Free) reset local disk on redeploy/sleep. Prefer entering **Authorized Amazon HTTPS Image URLs** (`*.media-amazon.com`) rather than relying on local `app/static/uploads/` files in ephemeral free hosting.
- **Required Production Environment Variables:** `FLASK_ENV=production`, `SECRET_KEY`, `DATABASE_URL`, `SITE_URL`, `SESSION_COOKIE_SECURE=true`, `AMAZON_AFFILIATE_TAG=jeevanandh0a2-21`, and optionally `AMAZON_PAAPI_ACCESS_KEY` / `AMAZON_PAAPI_SECRET_KEY`.

## Vercel public storefront

Import this GitHub repository with storefront as the Vercel Root Directory. The static site includes the published catalog and videos. The Flask admin portal, database, contact form and local credentials stay separate. Use a plan eligible for commercial traffic before launching the affiliate store.

To refresh after editing the local catalog, set DATABASE_URL to the catalog database, run python export_site.py from the repository root, review storefront/index.html and commit that file. Never commit your instance directory, uploads containing private information or environment credentials.
