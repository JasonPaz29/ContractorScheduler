"""Test rendered pages, account forms, and role-specific dashboards using sample data."""

import ast
import logging
import re
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.User import User
from app.models.Customer import Customer
from app.models.Contractor import Contractor
from app.models.Schedule import Schedule, VALID_CATEGORIES
from app.models.Appointment import Appointment, Status
from app.models.RecurringScheduleBlock import Recurrence


PREVIEW_PASSWORD = "preview-password-only"


def make_frontend_test_app():
    """Use a separate, in-memory database; never read or write the real app DB."""
    with patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite://"):
        app = create_app()
    app.config.update(
        TESTING=True, SECRET_KEY="frontend-tests-only", TEMPLATES_AUTO_RELOAD=True
    )
    with app.app_context():
        db.create_all()
        customer = Customer("Alex Morgan", "alex", "alex@example.com", PREVIEW_PASSWORD)
        contractor = Contractor("Sam Taylor", "sam", "sam@example.com", PREVIEW_PASSWORD)
        other_customer = Customer("Nina Patel", "private_customer", "private_customer@example.com", PREVIEW_PASSWORD)
        empty_customer = Customer("Robin Lee", "robin", "robin@example.com", PREVIEW_PASSWORD)
        schedule = Schedule(contractor=contractor)
        db.session.add_all([customer, contractor, other_customer, empty_customer, schedule])
        db.session.flush()
        start = (datetime.now() + timedelta(days=1)).replace(
            hour=9, minute=0, second=0, microsecond=0
        )
        for owner, offset, status in [
            (other_customer, 0, Status.ACCEPETED),
            (customer, 2, Status.ACCEPETED),
            (customer, 5, Status.PENDING),
            (other_customer, 28, Status.PENDING),
            (customer, 50, Status.REJECTED),
            (customer, 74, Status.CANCELED),
        ]:
            appointment = owner.request_appointment(
                start + timedelta(hours=offset),
                start + timedelta(hours=offset + 1),
                schedule,
            )
            appointment.status = status
            db.session.add(appointment)
        db.session.commit()
        app.config["PREVIEW_DAY"] = start.date().isoformat()
    return app


class FrontendTests(unittest.TestCase):
    def setUp(self):
        self.app = make_frontend_test_app()
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def sign_in(self, identifier):
        return self.client.post(
            "/auth/login", data={"identifier": identifier, "password": PREVIEW_PASSWORD}
        )

    def test_only_referenced_html_templates_exist(self):
        expected = {
            "home/index.html", "auth/login.html", "auth/register.html",
            "customer/dashboard.html", "contractor/dashboard.html",
        }
        templates = Path(self.app.template_folder)
        if not templates.is_absolute():
            templates = Path(self.app.root_path) / templates
        actual = {str(path.relative_to(templates)) for path in templates.rglob("*.html")}
        referenced = set()
        for route_file in (Path(self.app.root_path) / "routes").glob("*.py"):
            for node in ast.walk(ast.parse(route_file.read_text())):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "render_template":
                    referenced.add(node.args[0].value)
        self.assertEqual(actual, expected)
        self.assertEqual(actual, referenced)

    def test_routes_match_supported_endpoints(self):
        self.assertEqual(
            {rule.rule for rule in self.app.url_map.iter_rules()},
            {"/", "/auth/login", "/auth/register", "/auth/logout",
             "/customer/create_appointment/<int:contractor_id>",
             "/customer/cancel_appointment/<int:appointment_id>",
             "/customer/reschedule_appointment/<int:appointment_id>",
             "/contractor/confirm_appointment/<int:appointment_id>",
             "/contractor/reject_appointment/<int:appointment_id>",
             "/contractor/reschedule_appointment/<int:appointment_id>",
             "/contractor/cancel_appointment/<int:appointment_id>",
             "/contractor/create_long_break", "/contractor/create_recurring_break",
             "/customer/dashboard", "/customer/dashboard/<int:contractor_id>",
             "/contractor/dashboard", "/contractor/schedule", "/static/<path:filename>"},
        )

    def test_public_pages_and_static_assets_render(self):
        for url in ("/", "/auth/login", "/auth/register", "/static/css/site.css", "/static/js/site.js"):
            with self.subTest(url=url):
                with self.client.get(url) as response:
                    self.assertEqual(response.status_code, 200)
        registration_page = self.client.get("/auth/register").data
        self.assertIn(b'for="display_name"', registration_page)
        self.assertIn(b'name="email" type="email"', registration_page)
        self.assertIn(b'<select id="choice" name="choice" required>', registration_page)
        self.assertIn(b'<option value="customer">Customer</option>', registration_page)
        self.assertIn(b'<option value="contractor">Contractor</option>', registration_page)
        self.assertIn(b'name="identifier"', self.client.get("/auth/login").data)

    def test_failed_login_renders_error_and_preserves_identifier_only(self):
        response = self.client.post(
            "/auth/login", data={"identifier": "alex", "password": "wrong-password-sentinel"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'role="alert"', response.data)
        self.assertIn(b'value="alex"', response.data)
        self.assertNotIn(b"wrong-password-sentinel", response.data)

    def test_signup_creates_selected_account_type_and_success_feedback(self):
        for choice, model in (("customer", Customer), ("contractor", Contractor)):
            with self.subTest(choice=choice):
                username = f"new_{choice}"
                display_name = f"New {choice.title()}"
                response = self.client.post("/auth/register", data={
                    "display_name": display_name, "username": username, "email": f"{username}@EXAMPLE.COM",
                    "password": PREVIEW_PASSWORD, "choice": choice,
                }, follow_redirects=True)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Your account is ready", response.data)
                with self.app.app_context():
                    user = User.query.filter_by(username=username).one()
                    self.assertIsInstance(user, model)
                    self.assertEqual(user.display_name, display_name)
                    self.assertEqual(user.email, f"{username}@example.com")

    def test_duplicate_and_missing_registration_fields_render_errors(self):
        for data in [
            {"display_name": "Alex", "username": "alex", "email": "different@example.com", "password": PREVIEW_PASSWORD, "choice": "contractor"},
            {"username": "missing_name", "email": "missing_name@example.com", "password": PREVIEW_PASSWORD, "choice": "contractor"},
        ]:
            with self.subTest(data=data["username"]):
                response = self.client.post("/auth/register", data=data)
                self.assertEqual(response.status_code, 400)
                self.assertIn(b'role="alert"', response.data)
                self.assertIn(b'<option value="contractor" selected>', response.data)
                self.assertNotIn(PREVIEW_PASSWORD.encode(), response.data)

    def test_email_registration_errors_preserve_safe_values(self):
        for email in ("alex@example.com", "invalid-email", ""):
            with self.subTest(email=email):
                response = self.client.post("/auth/register", data={
                    "display_name": "Email Customer", "username": "email_customer",
                    "email": email, "password": PREVIEW_PASSWORD, "choice": "customer",
                })
                self.assertEqual(response.status_code, 400)
                self.assertIn(b'role="alert"', response.data)
                self.assertIn(f'value="{email}"'.encode(), response.data)
                self.assertIn(b'value="email_customer"', response.data)
                self.assertNotIn(PREVIEW_PASSWORD.encode(), response.data)
        with self.app.app_context():
            self.assertIsNone(User.query.filter_by(username="email_customer").first())

    def test_username_and_email_login_require_correct_password(self):
        for identifier in ("alex", "alex@example.com", "alex@EXAMPLE.COM"):
            with self.subTest(identifier=identifier):
                response = self.client.post("/auth/login", data={
                    "identifier": identifier, "password": "wrong-password-sentinel",
                })
                self.assertEqual(response.status_code, 400)
                self.assertIn(f'value="{identifier}"'.encode(), response.data)
                with self.client.session_transaction() as session:
                    self.assertNotIn("_user_id", session)
                self.assertEqual(self.sign_in(identifier).location, "/customer/dashboard")
                self.client.get("/auth/logout")

    def test_ambiguous_identifier_does_not_authenticate(self):
        with self.app.app_context():
            db.session.add(Customer("Other Alex", "alex@example.com", "other_alex@example.com", PREVIEW_PASSWORD))
            db.session.commit()
        response = self.sign_in("alex@example.com")
        self.assertEqual(response.status_code, 400)
        with self.client.session_transaction() as session:
            self.assertNotIn("_user_id", session)

    def test_dashboard_login_guards_and_role_redirects(self):
        for url in ("/customer/dashboard", "/contractor/dashboard", "/auth/logout"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn("/auth/login", response.location)
        self.assertEqual(self.sign_in("alex").location, "/customer/dashboard")
        self.assertEqual(self.client.get("/contractor/dashboard").location, "/customer/dashboard")
        self.client.get("/auth/logout")
        self.assertEqual(self.sign_in("sam").location, "/contractor/dashboard")
        self.assertEqual(self.client.get("/customer/dashboard").location, "/contractor/dashboard")

    def test_customer_calendar_keeps_other_customer_details_private(self):
        self.sign_in("alex")
        response = self.client.get("/customer/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-schedule-calendar="customer"', response.data)
        self.assertIn(b"Awaiting reply", response.data)
        self.assertNotIn(b"Nina Patel", response.data)
        self.assertNotIn(b"private_customer", response.data)

    def test_contractor_sees_schedule_and_pending_requests(self):
        self.sign_in("sam")
        response = self.client.get("/contractor/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-schedule-calendar="contractor"', response.data)
        self.assertIn(b"Nina Patel", response.data)
        self.assertIn(b"Awaiting your reply", response.data)

    def test_contractor_break_forms_save_and_show_breaks(self):
        self.sign_in("sam")
        page = self.client.get("/contractor/dashboard").get_data(as_text=True)
        self.assertIn('action="/contractor/create_long_break"', page)
        self.assertIn('action="/contractor/create_recurring_break"', page)
        self.assertIn('<option value="daily">Daily</option>', page)
        self.assertIn('<option value="weekly">Weekly</option>', page)

        start = (datetime.now() + timedelta(days=7)).replace(hour=12, minute=0, second=0, microsecond=0)
        end = start + timedelta(minutes=30)
        one_time = self.client.post("/contractor/create_long_break", data={
            "start_time": start.isoformat(), "end_time": end.isoformat(),
        }, follow_redirects=True)
        self.assertIn(b"One-time break added.", one_time.data)

        for repeat, hour in [("daily", 13), ("weekly", 14)]:
            with self.subTest(repeat=repeat):
                recurring = self.client.post("/contractor/create_recurring_break", data={
                    "start_time": start.replace(hour=hour).isoformat(),
                    "end_time": end.replace(hour=hour).isoformat(),
                    "type_of_break": repeat,
                }, follow_redirects=True)
                self.assertIn(b"Recurring break added.", recurring.data)
                self.assertIn(f"<strong>{repeat.title()} break".encode(), recurring.data)

        invalid = self.client.post("/contractor/create_recurring_break", data={
            "start_time": end.isoformat(), "end_time": start.isoformat(), "type_of_break": "daily",
        }, follow_redirects=True)
        self.assertIn(b"Choose an end time after the start time.", invalid.data)
        self.assertNotIn(b"Recurring break added.", invalid.data)

        with self.app.app_context():
            schedule = Contractor.query.filter_by(username="sam").one().schedule
            self.assertEqual([(block.start_time, block.end_time) for block in schedule.blocks], [(start, end)])
            self.assertCountEqual([block.type_of_break for block in schedule.recurring_blocks], [Recurrence.DAILY, Recurrence.WEEKLY])

    def test_schedule_setup_can_enable_auto_decline(self):
        with self.app.app_context():
            db.session.add(Contractor("Casey Green", "casey", "casey@example.com", PREVIEW_PASSWORD))
            db.session.commit()

        self.sign_in("casey")
        response = self.client.post("/contractor/schedule", data={
            "category": "IT support", "max_daily_appointments": "4", "allow_auto_decline": "on",
        }, follow_redirects=True)
        self.assertIn(b"Your schedule is ready", response.data)
        with self.app.app_context():
            self.assertTrue(Contractor.query.filter_by(username="casey").one().schedule.allow_auto_decline)

    def test_schedule_setup_shows_saved_service_details_on_both_dashboards(self):
        with self.app.app_context():
            contractor = Contractor("Casey Green", "casey", "casey@example.com", PREVIEW_PASSWORD)
            db.session.add(contractor)
            db.session.commit()
            contractor_id = contractor.id

        self.sign_in("casey")
        with patch.object(self.app.logger, "exception"):
            setup = self.client.get("/contractor/dashboard").get_data(as_text=True)
        self.assertIn('<select id="category" name="category" required>', setup)
        self.assertEqual(tuple(re.findall(r'<option value="([^"]+)">', setup)), VALID_CATEGORIES)
        self.assertIn('<textarea id="description" name="description"', setup)
        checkbox = re.search(r'<input[^>]+name="allow_auto_decline"[^>]*>', setup).group()
        self.assertIn('type="checkbox"', checkbox)
        self.assertNotIn("checked", checkbox)

        description = "Wi-Fi & device setup.\nOn-site visits available."
        response = self.client.post("/contractor/schedule", data={
            "category": "IT support", "description": description, "max_daily_appointments": "4",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your schedule is ready", response.data)
        self.assertIn(b'<p class="eyebrow">IT support</p>', response.data)
        self.assertIn(b"Wi-Fi &amp; device setup.\nOn-site visits available.", response.data)
        with self.app.app_context():
            self.assertFalse(Contractor.query.filter_by(username="casey").one().schedule.allow_auto_decline)

        self.client.get("/auth/logout")
        self.sign_in("alex")
        customer_page = self.client.get(f"/customer/dashboard/{contractor_id}")
        self.assertEqual(customer_page.status_code, 200)
        self.assertIn(b"<h1>Casey Green</h1>", customer_page.data)
        self.assertIn(b'<p class="eyebrow">IT support</p>', customer_page.data)
        self.assertIn(b"Wi-Fi &amp; device setup.\nOn-site visits available.", customer_page.data)

    def test_customer_empty_state_and_escaped_contractor_name(self):
        with self.app.app_context():
            contractor = Contractor.query.filter_by(username="sam").one()
            contractor.display_name = '<script>alert("xss")</script> ' + "Very long contractor name " * 4
            db.session.commit()
        self.sign_in("robin")
        response = self.client.get("/customer/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your appointments will appear here", response.data)
        self.assertNotIn(b'<script>alert("xss")</script>', response.data)
        self.assertIn(b"&lt;script&gt;", response.data)

    def test_missing_schedule_preserves_dashboard_with_retry_action(self):
        self.sign_in("alex")
        with patch("app.routes.customer_routes.get_booking_schedule", side_effect=ValueError("No schedule")):
            with self.assertLogs(self.app.logger, level=logging.ERROR):
                response = self.client.get("/customer/dashboard")
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Try loading the calendar again", response.data)
        self.assertIn(b"Your appointments", response.data)

    def test_logout_returns_home_and_removes_login(self):
        self.sign_in("alex")
        response = self.client.get("/auth/logout", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"You have been signed out", response.data)
        self.assertIn("/auth/login", self.client.get("/customer/dashboard").location)


if __name__ == "__main__":
    unittest.main()
