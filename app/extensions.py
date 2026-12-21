"""Centralized Flask extension instances."""

from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
migrate = Migrate()

login_manager.login_view = "admin.login"
login_manager.login_message = "Please sign in with an authorized administrator account."
login_manager.login_message_category = "warning"
login_manager.session_protection = "strong"
