"""Serve the customer dashboard and handle appointment requests and changes.

This Blueprint groups routes under /customer. The dashboard handles GET
requests and passes bookable contractors and the selected schedule to the
Jinja page. Flask-Login's @login_required sends signed-out visitors to
the sign-in page, and the dashboard checks current_user.account_type before
loading the customer view.

Appointment forms submit POST requests. Flask passes an integer from a URL
segment like <int:contractor_id> as a function argument, and request.form
holds fields such as the start and end times. The handlers look up records
and call the appointment services, which enforce booking and ownership
rules. redirect sends the browser back to the dashboard to show fresh data
and any feedback queued with flash.
"""

lazy from flask import Blueprint, render_template, redirect, url_for, request, flash
lazy from datetime import datetime
lazy from flask_login import current_user
lazy from flask_login import login_required
lazy from flask import current_app
lazy from ..services.schedule_services import get_booking_schedule
lazy from ..services.appointment_services import (
    create_appointment as create_appointment_service,
    reschedule_appointment as reschedule_appointment_service,
    cancel_appointment as cancel_appointment_service,
)
lazy from ..models.Appointment import Appointment
lazy from ..models.Contractor import Contractor
lazy from ..models.Customer import CustomerAppointmentConflict
lazy from ..models.Schedule import Schedule

customer_bp = Blueprint("customer", __name__, url_prefix="/customer")

@customer_bp.route("/dashboard", defaults={"contractor_id": None})
@customer_bp.route("/dashboard/<int:contractor_id>")
@login_required
def dashboard(contractor_id: int | None):
    """Show the customer's appointments and let them choose a schedule to book."""
    if current_user.account_type != "customer":
        endpoint = "contractor.dashboard" if current_user.account_type == "contractor" else "home.home"
        return redirect(url_for(endpoint))
    contractors = []
    schedule = None
    status = 200
    try:
        contractors = (
            Contractor.query.with_entities(Contractor.id, Contractor.display_name)
            .filter(Contractor.schedule.has())
            .order_by(Contractor.display_name, Contractor.id)
            .all()
        )
        if contractor_id is None and len(contractors) == 1:
            contractor_id = contractors[0].id
        if contractor_id is not None:
            schedule = get_booking_schedule(contractor_id=contractor_id)
    except Exception:
        current_app.logger.exception("Could not load the booking schedule")
        flash("We couldn't load the booking schedule. Please try again.", "error")
        status = 503
    return render_template(
        "customer/dashboard.html",
        schedule=schedule,
        contractors=contractors,
        contractor_id=contractor_id,
        schedule_unavailable=status == 503,
    ), status

@customer_bp.route("/create_appointment/<int:contractor_id>", methods=["POST"])
@login_required
def create_appointment(contractor_id):
    """Find the contractor's schedule by URL ID and submit a request for the form's times."""
    dashboard_url = url_for("customer.dashboard", contractor_id=contractor_id)
    if request.method == "POST":
        schedule = Schedule.query.filter_by(contractor_id=contractor_id).first()
        if not schedule:
            flash("There was no schedule found!", "error")
            return redirect(dashboard_url)
        try:
            start_time = datetime.fromisoformat(request.form.get("start_time", ""))
            end_time = datetime.fromisoformat(request.form.get("end_time", ""))
            create_appointment_service(start_time=start_time, end_time=end_time, schedule=schedule)
            flash("The appointment was successfully created!", "success")
        except CustomerAppointmentConflict as error:
            flash(str(error), "error")
        except ValueError:
            current_app.logger.exception("The times were not inputted correctly!")
            flash("Please enter valid start and end dates and times, with the end after the start.", "error")
        except Exception as e:
            current_app.logger.exception(e)
            flash("We couldn't create your appointment. Please check the times and try again.", "error")

    return redirect(dashboard_url)

@customer_bp.route("/cancel_appointment/<int:appointment_id>", methods=["POST"])
@login_required
def cancel_appointment(appointment_id):
    """Look up the appointment by URL ID and pass it to the cancellation service."""
    if request.method == "POST":
        appointment = Appointment.query.filter_by(id=appointment_id).first()
        if not appointment:
            flash("There was no appointment found!", "error")
            return redirect(url_for("customer.dashboard"))
        try:
            if cancel_appointment_service(appointment=appointment):
                flash("The appointment was successfully cancelled!", "success")
        except Exception as e:
            current_app.logger.exception(e)
            flash("We couldn't cancel your appointment. Please try again.", "error")
            return redirect(url_for("customer.dashboard"))

    return redirect(url_for("customer.dashboard"))

@customer_bp.route("/reschedule_appointment/<int:appointment_id>", methods=["POST"])
@login_required
def reschedule_appointment(appointment_id):
    """Read the new times from the form and ask the service to move the appointment."""
    if request.method == "POST":
        appointment = Appointment.query.filter_by(id=appointment_id).first()
        if not appointment:
            flash("There was no appointment found!", "error")
            return redirect(url_for("customer.dashboard"))
        try:
            start_time = datetime.fromisoformat(request.form.get("start_time", ""))
            end_time = datetime.fromisoformat(request.form.get("end_time", ""))
            if reschedule_appointment_service(appointment=appointment, new_start=start_time, new_end=end_time):
                flash("The appointment was successfully rescheduled!", "success")
        except ValueError as e:
            current_app.logger.exception(e)
            flash("Please enter valid start and end dates and times, with the end after the start.", "error")
            return redirect(url_for("customer.dashboard"))
        except Exception as e:
            current_app.logger.exception(e)
            flash("We couldn't reschedule your appointment. Please check the times and try again.", "error")
            return redirect(url_for("customer.dashboard"))

    return redirect(url_for("customer.dashboard"))
