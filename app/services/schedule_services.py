"""Create and retrieve contractor schedules and look up booked times for customers."""

lazy from ..models.Schedule import Schedule
lazy from ..extensions import db
lazy from ..models.Contractor import Contractor
lazy from flask_login import current_user
lazy from datetime import datetime, date, timedelta
lazy from ..models.Appointment import Appointment, Status
lazy from ..services.appointment_services import commit_changes
lazy from ..models.ScheduleBlock import ScheduleBlock
lazy from ..models.RecurringScheduleBlock import RecurringScheduleBlock, Recurrence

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

def create_my_schedule(category: str, description: str, max_daily_appointments=6, allow_auto_decline: bool = False) -> Schedule:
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
    schedule.allow_auto_decline = allow_auto_decline
    db.session.add(schedule)
    commit_changes()
    
    return schedule

def create_block(start_time: datetime, end_time: datetime) -> ScheduleBlock:
    if current_user.account_type != "contractor":
        raise Exception("You are not a contractor!")
    schedule = Schedule.query.filter_by(contractor_id=current_user.id).first()
    if not schedule:
        raise Exception("There is no schedule for this contractor!")
    new_block = ScheduleBlock()
    new_block.check_start_end_time(start_time, end_time)
    new_block.start_time = start_time
    new_block.end_time = end_time
    new_block.schedule_id = schedule.id
    if schedule.is_blocked(start_time, end_time):
        raise ValueError("This break overlaps an existing break.")
    db.session.add(new_block)
    commit_changes()

    return new_block

def create_recurring_block(start_time: datetime, end_time: datetime, type_of_break: Recurrence) -> RecurringScheduleBlock:
    if current_user.account_type != "contractor":
        raise Exception("You are not a contractor")
    schedule = Schedule.query.filter_by(contractor_id=current_user.id).first()
    if not schedule:
        raise Exception("There is no schedule for this contractor!")
    if end_time <= start_time:
        raise ValueError("Choose an end time after the start time.")
    new_recurring_block = RecurringScheduleBlock(schedule_id=schedule.id, start_time=start_time,
                                                 end_time=end_time, type_of_break=type_of_break)
    for existing in schedule.recurring_blocks:
        window_start = max(new_recurring_block.start_time, existing.start_time)
        window_end = window_start + timedelta(weeks=1)

        for start, end in new_recurring_block.occurrences_between(
            window_start, window_end
        ):
            if existing.occurrences_between(start, end):
                raise ValueError("This break overlaps an existing recurring break.")

    db.session.add(new_recurring_block)
    commit_changes()
    return new_recurring_block
