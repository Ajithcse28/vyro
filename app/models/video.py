"""YouTube and Instagram posts share the original video table for compatibility."""

from app.extensions import db
from app.models.user import utcnow


class YouTubeVideo(db.Model):
    """A video or post optionally linked to a product."""

    __tablename__ = "youtube_videos"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    youtube_url = db.Column(db.String(512), nullable=False)
    video_id = db.Column(db.String(32), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_published = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    product = db.relationship("Product", back_populates="videos")

    def __init__(
        self,
        *,
        title: str,
        youtube_url: str,
        video_id: str,
        description: str | None = None,
        product_id: int | None = None,
        is_published: bool = True,
    ) -> None:
        super().__init__()
        self.title = title
        self.youtube_url = youtube_url
        self.video_id = video_id
        self.description = description
        self.product_id = product_id
        self.is_published = is_published

    @property
    def is_instagram(self) -> bool:
        return self.youtube_url.startswith("https://www.instagram.com/")

    @property
    def platform(self) -> str:
        return "Instagram" if self.is_instagram else "YouTube"

    @property
    def embed_url(self) -> str:
        if self.is_instagram:
            return self.youtube_url + "embed/"
        return f"https://www.youtube-nocookie.com/embed/{self.video_id}"

    @property
    def thumbnail_url(self) -> str | None:
        if self.is_instagram:
            return None
        return f"https://i.ytimg.com/vi/{self.video_id}/hqdefault.jpg"

    def __repr__(self) -> str:
        return f"<YouTubeVideo {self.video_id}: {self.title}>"
