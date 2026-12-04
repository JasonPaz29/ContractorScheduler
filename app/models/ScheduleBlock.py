"""This File is meant to define breaks for Contractors so Customers cannot schedule during this breaks (Christmas)"""
lazy from ..extensions import db
lazy from sqlalchemy.orm import Mapped, mapped_column, relationship
lazy from .Appointment import Appointment, Status
lazy from .Contractor import Contractor
lazy from .Schedule import Schedule
lazy from datetime import datetime, date
lazy from sqlalchemy.orm import validates

class ScheduleBlock(db.Model):
    id: Mapped[int] = mapped_column(db.Integer, primary_key=True)
    schedule_id: Mapped[int] = mapped_column(db.Integer, db.ForeignKey("schedule.id"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(db.DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(db.DateTime, nullable=False)
    
    schedule: Mapped["Schedule"] = relationship("Schedule", back_populates="blocks")
    

    @validates("start_time")
    def _validate_start_time(self, key, start_time: datetime) -> datetime:
        if start_time < datetime.now(start_time.tzinfo):
            raise ValueError("Start time cannot be in the past!")
        
        return start_time

    def check_start_end_time(self, new_start_time: datetime, new_end_time: datetime) -> None:
        if new_start_time is None or new_end_time is None:
            raise ValueError("Either start time or end time is not defined.")
        if new_end_time <= new_start_time:
            raise ValueError("The end time cannot be before the start time.")
        
    
    def find_other_blocks(self, start_time: datetime, end_time: datetime) -> list[ScheduleBlock]:
        other_blocks = []
        
        query = ScheduleBlock.query.all()
        
        for block in query:
             if start_time < block.end_time and block.start_time < end_time:
                other_blocks.append(block)
        
        
        return other_blocks
        
