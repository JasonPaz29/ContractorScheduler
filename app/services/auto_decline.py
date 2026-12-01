from flask import app

lazy from ..models.Appointment import Appointment, Status
lazy from datetime import datetime, timedelta
lazy from ..services.appointment_services import commit_changes 
"""
This File is intended to decline appointments that the Contractor failed to decline on their own.
As of right now, it is not Implemented, but will be in coming updates as an option to the Contractor.
"""


def decline_old_appointments():
    query = Appointment.query.filter_by(status=Status.PENDING).all()
    appt_to_reject: list[Appointment] = []
    appt: Appointment #This is so IntelliSense can help me.
    for appt in query:
        if appt.start_time < datetime.now(appt.start_time.tzinfo) + timedelta(hours=1):
            appt.reject()
        commit_changes()
    
    
