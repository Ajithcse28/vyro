"""Authentication and account management forms."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, EqualTo, Length


class AdminLoginForm(FlaskForm):
    """Administrator login form."""

    username = StringField(
        "Username or Email",
        validators=[
            DataRequired(message="Please enter your username or email."),
            Length(min=2, max=120),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Please enter your password."),
            Length(min=8, max=128),
        ],
    )
    remember_me = BooleanField("Keep me signed in on this device")
    submit = SubmitField("Sign In to VYRO Admin")


class ChangePasswordForm(FlaskForm):
    """Secure password rotation form for logged-in administrators."""

    current_password = PasswordField(
        "Current Password",
        validators=[DataRequired(message="Enter your current password.")],
    )
    new_password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="Enter a new password."),
            Length(min=10, max=128, message="New password must be at least 10 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(message="Please confirm your new password."),
            EqualTo("new_password", message="New passwords do not match."),
        ],
    )
    submit = SubmitField("Update Password")
