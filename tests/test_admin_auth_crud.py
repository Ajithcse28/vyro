"""Tests for dual admin login, authorization, and full Admin CRUD modules."""

from io import BytesIO

from PIL import Image

from app.extensions import db
from app.models import Category, ContactMessage, Product, YouTubeVideo
from tests.conftest import extract_csrf_token, login_admin


def _make_png_bytes() -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", (32, 32), color=(0, 229, 255))
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


def test_admin_routes_require_authentication(client):
    protected = [
        "/admin/",
        "/admin/products",
        "/admin/products/new",
        "/admin/categories",
        "/admin/videos",
        "/admin/messages",
        "/admin/account",
    ]
    for path in protected:
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302
        assert "/admin/login" in resp.location


def test_both_admins_can_login_independently(client):
    resp1 = login_admin(client, "jeevanandhan", "JeevsStrongPass#2026")
    assert resp1.status_code == 200
    assert "Jeevanandhan S" in resp1.data.decode("utf-8")

    # Logout
    token = extract_csrf_token(resp1.data)
    client.post("/admin/logout", data={"csrf_token": token}, follow_redirects=True)

    # Second admin Haridharan
    resp2 = login_admin(client, "haridharan", "HariStrongPass#2026")
    assert resp2.status_code == 200
    assert "Haridharan" in resp2.data.decode("utf-8")


def test_admin_product_crud_and_upload_validation(app, client):
    dash = login_admin(client)
    assert "Amazon PA-API 5.0 Status" in dash.data.decode("utf-8")

    new_page = client.get("/admin/products/new")
    token = extract_csrf_token(new_page.data)

    with app.app_context():
        cat_id = Category.query.first().id

    # Reject fake image bytes masquerading as PNG
    bad_upload = client.post(
        "/admin/products/new",
        data={
            "csrf_token": token,
            "name": "Test USB-C Cable",
            "asin": "B0FAKE0001",
            "amazon_url": "https://www.amazon.in/dp/B0FAKE0001",
            "category_id": str(cat_id),
            "short_description": "Braided high-speed USB-C cable for daily use.",
            "description": "Detailed overview of braided high-speed USB-C cable.",
            "price_verification_status": "unverified",
            "publication_status": "draft",
            "image_file": (BytesIO(b"<script>alert(1)</script>"), "evil.png"),
        },
        content_type="multipart/form-data",
    )
    assert bad_upload.status_code == 200
    assert "Invalid or corrupted image file" in bad_upload.data.decode("utf-8")

    # Valid product create with valid Pillow PNG upload & verified price
    good_create = client.post(
        "/admin/products/new",
        data={
            "csrf_token": token,
            "name": "Anker Braided Cable",
            "asin": "B0ANKER123",
            "amazon_url": "https://www.amazon.in/dp/B0ANKER123",
            "category_id": str(cat_id),
            "short_description": "Durable 100W USB-C braided charging cable.",
            "description": "Long-lasting USB-C cable tested for fast charging power banks.",
            "specifications_raw": "Wattage: 100W\nLength: 1.8m",
            "price_verification_status": "verified",
            "price": "1299",
            "price_verification_note": "Verified on Amazon.in by admin",
            "publication_status": "published",
            "is_featured": "y",
            "image_file": (BytesIO(_make_png_bytes()), "cable.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert good_create.status_code == 200
    assert "Anker Braided Cable" in good_create.data.decode("utf-8")

    with app.app_context():
        created = Product.query.filter_by(asin="B0ANKER123").first()
        assert created is not None
        assert created.affiliate_url == "https://www.amazon.in/dp/B0ANKER123?tag=jeevanandh0a2-21"
        assert created.formatted_price == "₹1,299"
        assert created.image_url.startswith("/static/uploads/")
        created_id = created.id

    # Toggle publish -> draft
    prods_page = client.get("/admin/products")
    toggle_token = extract_csrf_token(prods_page.data)
    client.post(
        f"/admin/products/{created_id}/toggle-publish",
        data={"csrf_token": toggle_token},
        follow_redirects=True,
    )
    with app.app_context():
        assert db.session.get(Product, created_id).publication_status == "draft"

    # Draft is 404 to anonymous visitor, but visible to admin
    assert client.get("/products/anker-braided-cable").status_code == 200

    # Delete created product
    prods_page2 = client.get("/admin/products")
    del_token = extract_csrf_token(prods_page2.data)
    client.post(
        f"/admin/products/{created_id}/delete",
        data={"csrf_token": del_token},
        follow_redirects=True,
    )
    with app.app_context():
        assert db.session.get(Product, created_id) is None


def test_admin_categories_videos_messages_and_password_change(app, client):
    login_admin(client)

    # Category create + delete unused
    cat_page = client.get("/admin/categories")
    token = extract_csrf_token(cat_page.data)
    client.post(
        "/admin/categories",
        data={
            "csrf_token": token,
            "name": "Audio Gear",
            "description": "Wireless earbuds and studio headphones.",
            "icon_name": "headphones",
            "sort_order": "2",
        },
        follow_redirects=True,
    )
    with app.app_context():
        audio_cat = Category.query.filter_by(slug="audio-gear").first()
        assert audio_cat is not None
        audio_id = audio_cat.id

    cat_page2 = client.get("/admin/categories")
    del_cat_token = extract_csrf_token(cat_page2.data)
    client.post(
        f"/admin/categories/{audio_id}/delete",
        data={"csrf_token": del_cat_token},
        follow_redirects=True,
    )
    with app.app_context():
        assert db.session.get(Category, audio_id) is None

    # Video create + public display + delete
    vid_page = client.get("/admin/videos")
    vid_token = extract_csrf_token(vid_page.data)
    client.post(
        "/admin/videos",
        data={
            "csrf_token": vid_token,
            "title": "Xiaomi 20,000mAh Power Bank Review",
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "description": "Hands-on charging test.",
            "product_id": "0",
            "is_published": "y",
        },
        follow_redirects=True,
    )
    public_videos = client.get("/videos")
    assert "Xiaomi 20,000mAh Power Bank Review" in public_videos.data.decode("utf-8")

    with app.app_context():
        vid = YouTubeVideo.query.first()
        assert vid.video_id == "dQw4w9WgXcQ"
        vid_id = vid.id

    vid_page2 = client.get("/admin/videos")
    del_vid_token = extract_csrf_token(vid_page2.data)
    client.post(f"/admin/videos/{vid_id}/delete", data={"csrf_token": del_vid_token}, follow_redirects=True)
    with app.app_context():
        assert YouTubeVideo.query.count() == 0

    # Messages mark read + delete
    with app.app_context():
        msg = ContactMessage(
            name="Tester",
            email="tester@example.com",
            subject="Hello",
            message="Testing admin contact message lifecycle.",
        )
        db.session.add(msg)
        db.session.commit()
        msg_id = msg.id

    msg_page = client.get("/admin/messages")
    msg_token = extract_csrf_token(msg_page.data)
    client.post(f"/admin/messages/{msg_id}/toggle-read", data={"csrf_token": msg_token}, follow_redirects=True)
    with app.app_context():
        assert db.session.get(ContactMessage, msg_id).is_read is True

    msg_page2 = client.get("/admin/messages")
    del_msg_token = extract_csrf_token(msg_page2.data)
    client.post(f"/admin/messages/{msg_id}/delete", data={"csrf_token": del_msg_token}, follow_redirects=True)
    with app.app_context():
        assert db.session.get(ContactMessage, msg_id) is None

    # Password change
    acct_page = client.get("/admin/account")
    acct_token = extract_csrf_token(acct_page.data)
    pw_resp = client.post(
        "/admin/account",
        data={
            "csrf_token": acct_token,
            "current_password": "JeevsStrongPass#2026",
            "new_password": "NewStrongPassword#2026",
            "confirm_password": "NewStrongPassword#2026",
        },
        follow_redirects=True,
    )
    assert "updated securely" in pw_resp.data.decode("utf-8")

def test_expired_login_requires_fresh_form(client):
    response = client.post('/admin/login', data={'csrf_token':'expired','username':'haridharan','password':'test-only'})
    assert response.status_code == 303
    assert response.location.endswith('/admin/login')
    page = client.get(response.location)
    assert b'form expired' in page.data
    assert extract_csrf_token(page.data)
    assert client.get('/admin/').status_code == 302
    assert client.post('/admin/logout').status_code == 400
