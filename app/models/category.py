"""Product category model."""

from app.extensions import db
from app.models.user import utcnow


class Category(db.Model):
    """Category for organizing VYRO discovered products."""

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(96), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)
    icon_name = db.Column(db.String(40), nullable=False, default="cpu")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    products = db.relationship(
        "Product",
        back_populates="category",
        lazy="selectin",
        passive_deletes=True,
    )

    def __init__(
        self,
        *,
        name: str,
        slug: str,
        description: str | None = None,
        icon_name: str = "cpu",
        sort_order: int = 0,
    ) -> None:
        super().__init__()
        self.name = name
        self.slug = slug
        self.description = description
        self.icon_name = icon_name
        self.sort_order = sort_order

    @property
    def published_product_count(self) -> int:
        return sum(1 for product in self.products if product.publication_status == "published")

    def __repr__(self) -> str:
        return f"<Category {self.name}>"
