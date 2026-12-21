"""Tests for CSRF enforcement, open-redirect blocking, security headers, and SEO endpoints."""


def test_csrf_protection_blocks_forged_posts(client):
    resp = client.post(
        "/contact",
        data={
            "name": "Eve",
            "email": "eve@example.com",
            "subject": "Test",
            "message": "Attempt without CSRF token.",
        },
    )
    assert resp.status_code == 400


def test_security_headers_present(client):
    resp = client.get("/")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


def test_seo_sitemap_and_robots(client):
    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "Disallow: /admin/" in robots.data.decode("utf-8")

    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    xml = sitemap.data.decode("utf-8")
    assert "<urlset" in xml
    assert "/products/xiaomi-20000mah-power-bank" in xml


def test_draft_product_hidden_from_unauthenticated_users(app, client):
    from app.extensions import db
    from app.models import Category, Product

    with app.app_context():
        cat = Category.query.first()
        draft = Product(
            name="Hidden Draft Device",
            slug="hidden-draft-device",
            asin="B0DRAFT001",
            amazon_url="https://www.amazon.in/dp/B0DRAFT001",
            affiliate_url="https://www.amazon.in/dp/B0DRAFT001?tag=jeevanandh0a2-21",
            short_description="Draft item hidden from public.",
            description="Draft item description not published yet.",
            category_id=cat.id,
            publication_status="draft",
            price_verification_status="unverified",
        )
        db.session.add(draft)
        db.session.commit()

    resp = client.get("/products/hidden-draft-device")
    assert resp.status_code == 404


def test_open_redirect_blocked_on_admin_login(client):
    from tests.conftest import extract_csrf_token

    page = client.get("/admin/login?next=https://evil.example/phish")
    token = extract_csrf_token(page.data)
    resp = client.post(
        "/admin/login?next=https://evil.example/phish",
        data={
            "csrf_token": token,
            "username": "jeevanandhan",
            "password": "JeevsStrongPass#2026",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "evil.example" not in resp.location
    assert resp.location.endswith("/admin/")


def test_paapi_honestly_reports_unavailable_without_credentials(app):
    from app.services.amazon_paapi import fetch_amazon_item_via_paapi, get_paapi_status

    with app.app_context():
        status = get_paapi_status()
        assert status.configured is False
        snapshot, msg = fetch_amazon_item_via_paapi("B0DCZ3WDTB")
        assert snapshot is None
        assert "not configured" in msg.lower()
