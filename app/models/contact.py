"""Contact message model for storing user inquiries in MySQL."""

from datetime import datetime

from app.extensions import db
from app.models.user import utcnow


class ContactMessage(db.Model):
    """Visitor contact submission model."""

    __tablename__ = "contact_messages"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), nullable=False, index=True)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    read_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def __init__(
        self,
        *,
        name: str,
        email: str,
        subject: str,
        message: str,
        is_read: bool = False,
        read_at: datetime | None = None,
    ) -> None:
        super().__init__()
        self.name = name
        self.email = email
        self.subject = subject
        self.message = message
        self.is_read = is_read
        self.read_at = read_at

    def __repr__(self) -> str:
        return f"<ContactMessage {self.id} from {self.email}>"
