"""Tests for product discovery, search, filters, INR formatting, and Amazon affiliate rules."""

from decimal import Decimal

from app.extensions import db
from app.models import Category, Product
from app.models.product import format_inr
from app.services.affiliate import is_authorized_image_url, validate_and_build_affiliate_url


def test_initial_catalog_contains_only_owner_product(app):
    with app.app_context():
        products = Product.query.all()
        assert len(products) == 1
        p = products[0]
        assert p.name == "Xiaomi 20,000mAh Power Bank"
        assert p.asin == "B0DCZ3WDTB"
        assert p.affiliate_url == "https://www.amazon.in/dp/B0DCZ3WDTB?tag=jeevanandh0a2-21"
        assert p.has_verified_price is False
        assert p.formatted_price is None


def test_inr_formatting():
    assert format_inr(Decimal("1499")) == "₹1,499"
    assert format_inr(Decimal("124999")) == "₹1,24,999"
    assert format_inr(Decimal("999.50")) == "₹999.50"
    assert format_inr(None) is None


def test_affiliate_url_validation_and_tag_preservation():
    ok, clean, aff, err = validate_and_build_affiliate_url(
        "https://www.amazon.in/Xiaomi-Power-Bank/dp/B0DCZ3WDTB?ref=xyz",
        "B0DCZ3WDTB",
        "jeevanandh0a2-21",
    )
    assert ok is True
    assert err is None
    assert clean == "https://www.amazon.in/dp/B0DCZ3WDTB"
    assert aff == "https://www.amazon.in/dp/B0DCZ3WDTB?tag=jeevanandh0a2-21"

    bad_domain = validate_and_build_affiliate_url(
        "https://example.com/dp/B0DCZ3WDTB", "B0DCZ3WDTB", "jeevanandh0a2-21"
    )
    assert bad_domain[0] is False

    mismatch_asin = validate_and_build_affiliate_url(
        "https://www.amazon.in/dp/B000000000", "B0DCZ3WDTB", "jeevanandh0a2-21"
    )
    assert mismatch_asin[0] is False


def test_authorized_image_url_validator():
    assert is_authorized_image_url("https://m.media-amazon.com/images/I/61abc.jpg") is True
    assert is_authorized_image_url("http://m.media-amazon.com/images/I/61abc.jpg") is False
    assert is_authorized_image_url("https://untrusted-site.example/fake.jpg") is False
    assert is_authorized_image_url("/static/uploads/test123.png") is True


def test_product_detail_search_and_filter(app, client):
    resp = client.get("/products/xiaomi-20000mah-power-bank")
    assert resp.status_code == 200
    html = resp.data.decode("utf-8")
    assert "Xiaomi 20,000mAh Power Bank" in html
    assert "https://www.amazon.in/dp/B0DCZ3WDTB?tag=jeevanandh0a2-21" in html
    assert "Check Price on Amazon India" in html

    # Search match by ASIN
    search_resp = client.get("/search?q=B0DCZ3WDTB")
    assert search_resp.status_code == 200
    assert "Xiaomi 20,000mAh Power Bank" in search_resp.data.decode("utf-8")

    # Empty search result message
    empty_resp = client.get("/search?q=NonExistentQuantumGadget999")
    assert empty_resp.status_code == 200
    assert "No products matched your search" in empty_resp.data.decode("utf-8")

    # Category filter
    cat_resp = client.get("/categories/power-charging")
    assert cat_resp.status_code == 200
    assert "Xiaomi 20,000mAh Power Bank" in cat_resp.data.decode("utf-8")


def test_verified_price_sorting(app, client):
    with app.app_context():
        cat = Category.query.first()
        p2 = Product(
            name="Verified Sample Charger",
            slug="verified-sample-charger",
            asin="B0TEST0001",
            amazon_url="https://www.amazon.in/dp/B0TEST0001",
            affiliate_url="https://www.amazon.in/dp/B0TEST0001?tag=jeevanandh0a2-21",
            short_description="Test charger with verified INR price.",
            description="Test charger detailed description for verified sorting.",
            price=Decimal("1499"),
            currency="INR",
            category_id=cat.id,
            publication_status="published",
            price_verification_status="verified",
        )
        db.session.add(p2)
        db.session.commit()

    resp = client.get("/products?sort=price_asc")
    html = resp.data.decode("utf-8")
    assert "₹1,499" in html
    assert html.index("Verified Sample Charger") < html.index("Xiaomi 20,000mAh Power Bank")
