"""This File is meant to define breaks repeatedly for Contractors so Customers cannot schedule during this breaks (e.g. Lunch Break)"""
lazy from ..extensions import db
lazy from sqlalchemy.orm import Mapped, mapped_column, relationship
lazy from .Appointment import Appointment, Status
lazy from .Contractor import Contractor
lazy from .Schedule import Schedule
lazy from datetime import datetime, date, timedelta
lazy from sqlalchemy.orm import validates
lazy from enum import Enum

class Recurrence(Enum):
    DAILY = 1,
    WEEKLY = 2,

class RecurringScheduleBlock(db.Model):
    
    def __init__(self, schedule_id, start_time, end_time, type_of_break):
        self.schedule_id = schedule_id
        self.start_time = start_time
        self.end_time = end_time
        self.type_of_break = type_of_break
    id: Mapped[int] = mapped_column(db.Integer, primary_key=True)
    schedule_id: Mapped[int] = mapped_column(db.Integer, db.ForeignKey("schedule.id"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(db.DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(db.DateTime, nullable=False)
    type_of_break: Mapped[Recurrence] = mapped_column(db.Enum(Recurrence), nullable=False)
    
    schedule: Mapped["Schedule"] = relationship("Schedule", back_populates="recurring_blocks")
    
        
    @validates("start_time")
    def _validate_start_time(self, key, start_time: datetime) -> datetime:
        if start_time < datetime.now(start_time.tzinfo):
            raise ValueError("The start time cannot be in the past!")
        
        return start_time


    def occurrences_between(self, start: datetime, end: datetime) -> tuple[tuple[datetime, datetime], ...]:
        """"
        The way this function works is we take the start time, run through all the times until
        the end date and return all those values back as a tuple
        """
        if end <= start:
            return ()

        step = timedelta(days=1 if self.type_of_break == Recurrence.DAILY else 7)
        occurrence_start = self.start_time
        occurrence_end = self.end_time
        occurrences = []

        while occurrence_start < end:
            if start < occurrence_end:
                occurrences.append((occurrence_start, occurrence_end))

            occurrence_start += step
            occurrence_end += step

        return tuple(occurrences)
        
    
        
        

        
