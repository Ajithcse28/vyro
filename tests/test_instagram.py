from app.models import Product, YouTubeVideo
from app.services.video_links import video_source
from tests.conftest import extract_csrf_token, login_admin


def test_instagram_urls():
    assert video_source("https://instagram.com/creator/reels/AB_CD-123/?igsh=secret") == (
        "AB_CD-123", "https://www.instagram.com/reel/AB_CD-123/")
    assert video_source("https://www.instagram.com/p/Test_123/")[0] == "Test_123"
    for url in ("https://instagram.com.example.org/reel/ABC123/",
                "https://instagram.com/example/", "javascript:noop", "https://[broken",
                "https://instagram.com/p/ABCDEF/embed/"):
        assert video_source(url) is None


def test_publish_and_hide_reel(app, client):
    login_admin(client)
    product = Product.query.first()
    url = "/admin/videos"
    from markupsafe import escape
    from app.extensions import db
    product.image_url = "https://example.org/photo.jpg"
    db.session.commit()
    form = client.get(url).get_data(as_text=True)
    assert f'product-preview-{product.id}' in form
    link = f'class="video-product" href="{escape(product.affiliate_url)}"'
    assert link in form
    token = extract_csrf_token(form.encode())
    data = dict(title="Clip for testing", youtube_url="https://instagram.com/reel/Ab12_X-9012/?igsh=test",
                product_id=product.id, csrf_token=token, is_published="y")
    assert client.post(url, data=data).status_code == 302
    item = YouTubeVideo.query.one()
    assert item.platform == "Instagram"
    pages = ["/", "/videos", "/products/" + product.slug]
    for path in pages:
        html = client.get(path).get_data(as_text=True)
        assert "https://www.instagram.com/reel/Ab12_X-9012/embed/" in html
        assert link in html and 'src="https://example.org/photo.jpg"' in html
        assert "Watch on Instagram" in html and "igsh=test" not in html
    data["video_id_db"] = item.id
    data.pop("is_published")
    assert client.post(url, data=data).status_code == 302
    for path in pages:
        assert b"Ab12_X-9012" not in client.get(path).data
