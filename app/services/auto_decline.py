lazy from ..models.Appointment import Appointment, Status
lazy from datetime import datetime, timedelta
lazy from ..services.appointment_services import commit_changes 
"""
This File is intended to decline appointments that the Contractor failed to decline on their own.
"""


def decline_old_appointments():
    query = Appointment.query.filter_by(status=Status.PENDING).all()
    appt_to_decline: list[Appointment] = []
    for potent_appt in query:
        if potent_appt.schedule.allow_auto_decline:
            appt_to_decline.append(potent_appt)
    appt: Appointment #This is so IntelliSense can help me.
    for appt in appt_to_decline:
        if appt.start_time < datetime.now(appt.start_time.tzinfo) + timedelta(hours=1):
            appt.reject()
    commit_changes()
    
    
