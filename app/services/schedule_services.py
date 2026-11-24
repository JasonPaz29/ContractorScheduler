"""Create and retrieve contractor schedules and look up booked times for customers."""

lazy from ..models.Schedule import Schedule
lazy from ..extensions import db
lazy from ..models.Contractor import Contractor
lazy from flask_login import current_user
lazy from datetime import datetime, date
lazy from ..models.Appointment import Appointment, Status
lazy from ..services.appointment_services import commit_changes

def get_my_schedule() -> Schedule:
    if current_user.account_type != "contractor":
        raise Exception("You are not a contractor!")
    
    schedule = Schedule.query.filter_by(contractor_id=current_user.id).first()
    
    if not schedule:
        raise Exception("A schedule does not exist for this contractor!")
    
    return schedule

def get_booking_schedule(contractor_id: int) -> Schedule:
    if current_user.account_type != "customer":
        raise Exception("You are not a customer!")
    

    contractor = Contractor.query.filter_by(id=contractor_id).first()
    
    if not contractor:
        raise Exception("There is no contractor!")
    
    schedule = Schedule.query.filter_by(contractor_id=contractor.id).first()
    
    if not schedule:
        raise Exception("This contractor does not have a schedule!")
    
    return schedule

def get_busy_times(day: date, contractor_id: int) -> list[dict[str, str]]:
    if current_user.account_type != "customer":
        raise Exception("You are not a customer!")
    
    schedule = get_booking_schedule(contractor_id=contractor_id)
    
    appointments = schedule.get_appointments_for_day(day)
    confirmed_appointments = []
    for appointment in appointments:
        if appointment.status == Status.ACCEPETED:
            confirmed_appointments.append({"start": appointment.start_time.isoformat(), "end": appointment.end_time.isoformat()})
    
    return confirmed_appointments

def create_my_schedule(category: str, description: str, max_daily_appointments=6) -> Schedule:
    if current_user.account_type != "contractor":
        raise Exception("You are not a contractor!")
    
    if max_daily_appointments <= 0:
        raise Exception("You are not allowed to have less than or 0 appoinments!")
    existing_schedule = Schedule.query.filter_by(contractor_id=current_user.id).first()
    if existing_schedule:
        raise Exception("A schedule for this contractor already exists!")
    schedule = Schedule()
    schedule.max_daily_appointments = max_daily_appointments
    schedule.contractor_id = current_user.id 
    schedule.description = description
    schedule.category = category
    db.session.add(schedule)
    commit_changes()
    
    return schedule