"""Tests for public VYRO pages, navigation, creator details, and error handling."""


def test_public_pages_render_successfully(client):
    routes = [
        "/",
        "/products",
        "/categories",
        "/search",
        "/videos",
        "/about",
        "/contact",
        "/privacy-policy",
        "/terms",
        "/affiliate-disclosure",
        "/admin/login",
    ]
    for route in routes:
        resp = client.get(route)
        assert resp.status_code == 200, f"Expected 200 on {route}, got {resp.status_code}"


def test_homepage_contains_brand_creator_and_initial_product_only(client):
    resp = client.get("/")
    html = resp.data.decode("utf-8")
    assert "VYRO" in html
    assert "Discover • Review • Choose" in html
    assert "Jeevanandhan S" in html
    assert "Xiaomi 20,000mAh Power Bank" in html
    assert "B0DCZ3WDTB" in html
    assert "https://www.amazon.in/dp/B0DCZ3WDTB?tag=jeevanandh0a2-21" in html
    # Never invent fake prices or fake ratings
    assert "Check Live Price on Amazon" in html


def test_creator_social_links_present_on_about_and_footer(client):
    resp = client.get("/about")
    html = resp.data.decode("utf-8")
    assert "https://www.youtube.com/channel/UCPHJvO8T4Vwutwrmt-V9HuA" in html
    assert "https://www.instagram.com/itsme_jeevs/" in html
    assert "itsmejeevs2418@gmail.com" in html


def test_custom_404_error_page(client):
    resp = client.get("/this-page-does-not-exist-vyro")
    assert resp.status_code == 404
    html = resp.data.decode("utf-8")
    assert "Page Not Found" in html
    assert "Return Home" in html
