"""Product and ProductImage models with strict price/affiliate integrity."""

import json
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.extensions import db
from app.models.user import utcnow
from app.services.catalog_photos import catalog_photo


def format_inr(amount: Decimal | float | int | None) -> str | None:
    """Format a numeric INR value using Indian digit grouping (e.g., ₹1,499 or ₹1,24,999)."""
    if amount is None:
        return None
    value = Decimal(str(amount))
    if value < 0:
        return None

    # Drop .00 for whole rupee prices, preserve two decimals if non-zero paise
    if value == value.to_integral_value():
        integer_part = str(int(value))
        decimal_part = ""
    else:
        rounded = f"{value:.2f}"
        integer_part, dec = rounded.split(".")
        decimal_part = f".{dec}"

    if len(integer_part) <= 3:
        grouped = integer_part
    else:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        grouped = ",".join(reversed(parts)) + "," + last_three

    return f"₹{grouped}{decimal_part}"


class Product(db.Model):
    """Amazon affiliate product model."""

    __tablename__ = "products"
    __table_args__ = (
        db.CheckConstraint(
            "publication_status IN ('published', 'draft')",
            name="ck_products_publication_status",
        ),
        db.CheckConstraint(
            "price_verification_status IN ('verified', 'unverified', 'unavailable')",
            name="ck_products_price_verification_status",
        ),
        db.CheckConstraint("price IS NULL OR price >= 0", name="ck_products_non_negative_price"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(220), unique=True, nullable=False, index=True)
    asin = db.Column(db.String(10), unique=True, nullable=False, index=True)
    amazon_url = db.Column(db.String(512), nullable=False)
    affiliate_url = db.Column(db.String(512), nullable=False)
    short_description = db.Column(db.String(320), nullable=False)
    description = db.Column(db.Text, nullable=False)
    specifications_json = db.Column(db.Text, nullable=True, default="[]")

    price = db.Column(db.Numeric(12, 2), nullable=True)
    currency = db.Column(db.String(8), nullable=False, default="INR")
    image_url = db.Column(db.String(512), nullable=True)

    category_id = db.Column(
        db.Integer,
        db.ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    publication_status = db.Column(
        db.String(20), nullable=False, default="draft", index=True
    )
    is_featured = db.Column(db.Boolean, nullable=False, default=False, index=True)

    price_verification_status = db.Column(
        db.String(24), nullable=False, default="unverified"
    )
    price_verification_note = db.Column(db.String(255), nullable=True)
    last_price_verified_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("Category", back_populates="products", lazy="joined")
    images = db.relationship(
        "ProductImage",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductImage.sort_order.asc(), ProductImage.id.asc()",
        lazy="selectin",
    )
    videos = db.relationship(
        "YouTubeVideo",
        back_populates="product",
        lazy="selectin",
    )

    def __init__(
        self,
        *,
        name: str,
        slug: str,
        asin: str,
        amazon_url: str,
        affiliate_url: str,
        short_description: str,
        description: str,
        category_id: int,
        specifications_json: str | None = "[]",
        price: Decimal | float | int | None = None,
        currency: str = "INR",
        image_url: str | None = None,
        publication_status: str = "draft",
        is_featured: bool = False,
        price_verification_status: str = "unverified",
        price_verification_note: str | None = None,
        last_price_verified_at: datetime | None = None,
    ) -> None:
        super().__init__()
        self.name = name
        self.slug = slug
        self.asin = asin
        self.amazon_url = amazon_url
        self.affiliate_url = affiliate_url
        self.short_description = short_description
        self.description = description
        self.category_id = category_id
        self.specifications_json = specifications_json
        self.price = price
        self.currency = currency
        self.image_url = image_url
        self.publication_status = publication_status
        self.is_featured = is_featured
        self.price_verification_status = price_verification_status
        self.price_verification_note = price_verification_note
        self.last_price_verified_at = last_price_verified_at

    @property
    def is_published(self) -> bool:
        return self.publication_status == "published"

    @property
    def has_verified_price(self) -> bool:
        return self.price is not None and self.price_verification_status == "verified"

    @property
    def formatted_price(self) -> str | None:
        if not self.has_verified_price:
            return None
        return format_inr(self.price)

    @property
    def primary_image_src(self) -> str | None:
        if self.image_url:
            return self.image_url
        for img in self.images:
            if img.is_primary:
                return img.image_url
        if self.images:
            return self.images[0].image_url
        return catalog_photo(self.asin)

    @property
    def specifications(self) -> list[dict[str, str]]:
        """Return structured specification rows as [{'label': ..., 'value': ...}]."""
        if not self.specifications_json:
            return []
        try:
            data: Any = json.loads(self.specifications_json)
        except (ValueError, TypeError):
            return []

        if isinstance(data, dict):
            return [
                {"label": str(k).strip(), "value": str(v).strip()}
                for k, v in data.items()
                if str(k).strip() and str(v).strip()
            ]
        if isinstance(data, list):
            rows = []
            for item in data:
                if isinstance(item, dict):
                    label = str(item.get("label", "")).strip()
                    value = str(item.get("value", "")).strip()
                    if label and value:
                        rows.append({"label": label, "value": value})
            return rows
        return []

    def set_specifications(self, spec_list: list[dict[str, str]]) -> None:
        cleaned = [
            {"label": item["label"].strip(), "value": item["value"].strip()}
            for item in spec_list
            if item.get("label", "").strip() and item.get("value", "").strip()
        ]
        self.specifications_json = json.dumps(cleaned, ensure_ascii=False)

    def __repr__(self) -> str:
        return f"<Product {self.asin}: {self.name}>"


class ProductImage(db.Model):
    """Authorized product images linked to a Product."""

    __tablename__ = "product_images"
    __table_args__ = (
        db.CheckConstraint(
            "source_type IN ('paapi', 'authorized_url', 'admin_upload')",
            name="ck_product_images_source_type",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    image_url = db.Column(db.String(512), nullable=False)
    alt_text = db.Column(db.String(200), nullable=False)
    source_type = db.Column(db.String(32), nullable=False, default="authorized_url")
    is_primary = db.Column(db.Boolean, nullable=False, default=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    product = db.relationship("Product", back_populates="images")

    def __init__(
        self,
        *,
        product_id: int,
        image_url: str,
        alt_text: str,
        source_type: str = "authorized_url",
        is_primary: bool = False,
        sort_order: int = 0,
    ) -> None:
        super().__init__()
        self.product_id = product_id
        self.image_url = image_url
        self.alt_text = alt_text
        self.source_type = source_type
        self.is_primary = is_primary
        self.sort_order = sort_order

    def __repr__(self) -> str:
        return f"<ProductImage product_id={self.product_id} primary={self.is_primary}>"
