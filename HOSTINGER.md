# VYRO on Hostinger

For standard hosting back up any existing site, then extract vyro-static.zip in the domain's public_html. Check that index.html is at the root. This static catalog has no server-side features. Run python export_site.py again after changes and replace the static page.

For Flask use a Linux VPS. Extract vyro-vps.zip outside public_html. Use a non-root service user and Python 3.11 with a virtual environment. Install with pip install -r requirements.txt. Create a private .env in the app directory with FLASK_ENV=production, SITE_URL set to the HTTPS domain, a persistent random SECRET_KEY, DATABASE_URL for an empty MySQL database and AMAZON_AFFILIATE_TAG set to your own tag before seeding. Keep .env private. Run these commands from that directory with the environment activated.

    flask --app wsgi db upgrade
    flask --app wsgi seed-initial
    python import_catalog.py
    flask --app wsgi create-admins
    gunicorn --bind 127.0.0.1:8000 --workers 2 wsgi:app

Run Gunicorn as a supervised service and proxy HTTPS through Nginx to that loopback address. Configure backups, mail delivery and admin login rate limiting. Check the product, tag, disclosure, contact details and domain registration in your affiliate account before publishing. Existing saved product links require separate review if you change tags.


## External images

Review permission to use the externally hosted photos in app/services/catalog_photos.py before publishing. The ZIP contains links only. Replace them with your authorized images as needed and rerun python export_site.py. Remote hosts can change these photos. For the static export use HTTPS image URLs.
