"""Visitor contact form with strict validation."""

from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length


class ContactForm(FlaskForm):
    """Public contact form stored in MySQL."""

    name = StringField(
        "Full Name",
        validators=[
            DataRequired(message="Please enter your name."),
            Length(min=2, max=120, message="Name must be between 2 and 120 characters."),
        ],
    )
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Please enter your email address."),
            Email(message="Please provide a valid email address."),
            Length(max=160),
        ],
    )
    subject = StringField(
        "Subject",
        validators=[
            DataRequired(message="Please enter a subject."),
            Length(min=3, max=200, message="Subject must be between 3 and 200 characters."),
        ],
    )
    message = TextAreaField(
        "Message",
        validators=[
            DataRequired(message="Please enter your message."),
            Length(min=10, max=4000, message="Message must be between 10 and 4000 characters."),
        ],
    )
    submit = SubmitField("Send Message")


class ReplyForm(FlaskForm):
    body = TextAreaField("Your reply", validators=[
        DataRequired(message="Write a reply before sending."),
        Length(max=4000),
    ])
