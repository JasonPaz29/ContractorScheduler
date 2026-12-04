"""Serve the contractor dashboard and handle changes to the contractor's schedule.

This Blueprint puts its routes under /contractor. Flask calls dashboard for
a GET and uses render_template to pass the schedule to the Jinja page.
@login_required comes from Flask-Login and sends signed-out visitors to the
sign-in page. The dashboard checks current_user.account_type before loading
the schedule. The services and models check who can change it.

Schedule setup and appointment actions accept POST requests from dashboard
forms. Flask puts submitted fields in request.form and passes a URL segment
like <int:appointment_id> to the handler as an integer. Each action calls a
service, then redirects to the dashboard so the browser fetches a fresh page
with updated data and any messages queued by flash.
"""

lazy from flask import Blueprint, render_template, redirect, url_for, request, flash
lazy from flask_login import current_user
lazy from flask_login import login_required
lazy from flask import current_app
lazy from ..services.schedule_services import get_my_schedule, create_my_schedule, create_block, create_recurring_block
lazy from ..models.Appointment import Appointment
lazy from ..services.appointment_services import (
    confirm_appointment as confirm_appointment_service,
    reject_appointment as reject_appointment_service,
    reschedule_appointment as reschedule_appointment_service,
    cancel_appointment as cancel_appointment_service,
)
lazy from datetime import datetime
lazy from ..models.RecurringScheduleBlock import Recurrence
contractor_bp = Blueprint("contractor", __name__, url_prefix="/contractor")

@contractor_bp.route("/dashboard")
@login_required
def dashboard():
    """Show the signed-in contractor's schedule or the setup form if unavailable."""
    if current_user.account_type != "contractor":
        endpoint = "customer.dashboard" if current_user.account_type == "customer" else "home.home"
        return redirect(url_for(endpoint))
    try:
        schedule = get_my_schedule()
    except Exception:
        current_app.logger.exception("Could not load the contractor schedule")
        return render_template("contractor/dashboard.html", schedule=None), 503
    return render_template("contractor/dashboard.html", schedule=schedule)


@contractor_bp.route('/schedule', methods=['POST'])
@login_required
def create_schedule():
    """Read the daily appointment limit from the form and create the schedule."""

    if request.method == "POST":
        try:
            max_daily_appointments = int(request.form.get("max_daily_appointments", ""))
            category = str(request.form.get("category", ""))
            description = str(request.form.get("description", ""))
            allow_auto_decline = bool(request.form.get("allow_auto_decline"))
            create_my_schedule(category, description, max_daily_appointments, allow_auto_decline)
            flash("Your schedule is ready. You can now receive appointment requests.", "success")
        except ValueError as e:
            flash(f"An error has occured: {e}", "error")
        except Exception as e:
            flash(f"An error has occured: {e}", "error")


    return redirect(url_for("contractor.dashboard"))

@contractor_bp.route("/confirm_appointment/<int:appointment_id>", methods=["POST"])
@login_required
def confirm_appointment(appointment_id):
    """Look up the request by its URL ID and ask the service to confirm the slot."""
    if request.method == "POST":
        appointment = Appointment.query.filter_by(id=appointment_id).first()
        if not appointment:
            flash("The appointment was not found!", "error")
            return redirect(url_for("contractor.dashboard"))
        try:
            if not confirm_appointment_service(appointment=appointment):
                flash("The appointment couldn't be confirmed. Check for conflicts and the daily appointment limit.", "error")
        except Exception as e:
            current_app.logger.exception(e)
            flash("The appointment could not be confirmed!", "error")
            return redirect(url_for("contractor.dashboard"))

    return redirect(url_for("contractor.dashboard"))

@contractor_bp.route("/reject_appointment/<int:appointment_id>", methods=["POST"])
@login_required
def reject_appointment(appointment_id):
    """Look up the request and pass it to the service to mark it as declined."""
    if request.method == "POST":
        appointment = Appointment.query.filter_by(id=appointment_id).first()
        if not appointment:
            flash("The appointment was not found!", "error")
            return redirect(url_for("contractor.dashboard"))

        try:
            if not reject_appointment_service(appointment=appointment):
                flash("The appointment could not be rejected.", "error")
        except Exception as e:
            current_app.logger.exception(e)
            flash("The appointment failed to be rejected", "error")
            return redirect(url_for("contractor.dashboard"))

    return redirect(url_for("contractor.dashboard"))

@contractor_bp.route("/reschedule_appointment/<int:appointment_id>", methods=["POST"])
@login_required
def reschedule_appointment(appointment_id):
    """Parse the submitted start and end times and pass them to the service."""
    if request.method == "POST":
        appointment = Appointment.query.filter_by(id=appointment_id).first()
        if not appointment:
            flash("The appointment was not found", "error")
            return redirect(url_for("contractor.dashboard"))
        try:
            start_time = datetime.fromisoformat(request.form.get("start_time", ""))
            end_time = datetime.fromisoformat(request.form.get("end_time", ""))
            if reschedule_appointment_service(appointment=appointment, new_start=start_time, new_end=end_time):
                flash("The appointment was successfully rescheduled!", "success")
        except ValueError as e:
            current_app.logger.exception(e)
            flash("Please enter valid start and end dates and times, with the end after the start.", "error")
            return redirect(url_for("contractor.dashboard"))
        except Exception as e:
            current_app.logger.exception(e)
            flash("The appointment could not successfully be rescheduled", "error")
            return redirect(url_for("contractor.dashboard"))

    return redirect(url_for("contractor.dashboard"))

@contractor_bp.route("/cancel_appointment/<int:appointment_id>", methods=["POST"])
@login_required
def cancel_appointment(appointment_id):
    """Look up the appointment and ask the service to cancel it."""
    if request.method == "POST":
        appointment = Appointment.query.filter_by(id=appointment_id).first()
        if not appointment:
            flash("The apointment was not found", "error")
            return redirect(url_for("contractor.dashboard"))

        try:
            if cancel_appointment_service(appointment=appointment):
                flash("The appointment was successfully cancelled", "success")
        except Exception as e:
            current_app.logger.exception(e)
            flash("The appointment could not be cancelled!", "error")
            return redirect(url_for("contractor.dashboard"))
    return redirect(url_for("contractor.dashboard"))

def _read_break_times() -> tuple[datetime, datetime]:
    try:
        start_time = datetime.fromisoformat(request.form.get("start_time", ""))
        end_time = datetime.fromisoformat(request.form.get("end_time", ""))
    except ValueError:
        raise ValueError("Enter valid start and end dates and times.") from None
    return start_time, end_time


@contractor_bp.route("/create_long_break", methods=["POST"])
@login_required
def create_long_break():
    try:
        create_block(*_read_break_times())
        flash("One-time break added.", "success")
    except ValueError as error:
        flash(str(error), "error")
    except Exception:
        current_app.logger.exception("Could not create a one-time break")
        flash("The break could not be saved. Try again.", "error")
    return redirect(url_for("contractor.dashboard"))

@contractor_bp.route("/create_recurring_break", methods=["POST"])
@login_required
def create_recurring_break():
    try:
        start_time, end_time = _read_break_times()
        repeat = {"daily": Recurrence.DAILY, "weekly": Recurrence.WEEKLY}.get(
            request.form.get("type_of_break", "")
        )
        if repeat is None:
            raise ValueError("Choose whether the break repeats daily or weekly.")
        create_recurring_block(start_time, end_time, repeat)
        flash("Recurring break added.", "success")
    except ValueError as error:
        flash(str(error), "error")
    except Exception:
        current_app.logger.exception("Could not create a recurring break")
        flash("The break could not be saved. Try again.", "error")
    return redirect(url_for("contractor.dashboard"))
