"""Serve the public landing page at the root URL.

The Flask app registers the home Blueprint with no URL prefix. When the
browser sends a GET request to /, Flask uses @home_bp.route to find and call
home(). render_template renders home/index.html from the templates folder
and returns the HTML to the browser.
"""

lazy from flask import Blueprint, render_template, redirect, url_for, request, flash
lazy from ..services.login_services import logout as logout_service, login as login_service, register as register_service
lazy from flask_login import current_user

home_bp = Blueprint("home", __name__)

@home_bp.route("/")
def home():
    return render_template('home/index.html')