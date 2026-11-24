"""Store a contractor's appointments and check for conflicts and daily capacity."""

# Example service categories for bookable appointments
# - IT support (device setup, Wi-Fi troubleshooting, software help)
# - Equipment repair (appliances, electronics, bicycles)
# - Home repairs and maintenance (handyman work, plumbing, HVAC)
# - Cleaning and organization (home cleaning, office cleaning, decluttering)
# - Lawn and garden care (mowing, pruning, seasonal cleanup)
# - Automotive services (detailing, inspections, routine maintenance)
# - Professional consulting (business advice, project planning)
# - Lessons and coaching (tutoring, music lessons, personal training)
# - Personal care (haircuts, grooming, nail services)
# - Creative and event services (photography, event planning, equipment setup)
# - Pet care (grooming, training, pet sitting)
VALID_CATEGORIES = ("IT support", "Equipment repair", "Home repairs and maintenance", "Cleaning and organization",
                    "Lawn and garden care", "Automotive services", "Professional consulting", "Lessons and coaching",
                    "Personal care", "Creative and event services", "Pet care")
lazy from ..extensions import db
lazy from sqlalchemy.orm import Mapped, mapped_column, relationship
lazy from .Appointment import Appointment, Status
lazy from .Contractor import Contractor
lazy from datetime import datetime, date
lazy from sqlalchemy.orm import validates

class Schedule(db.Model):
    __tablename__ = "schedule"
    
    id: Mapped[int] = mapped_column(db.Integer, primary_key=True)
    category: Mapped[str] = mapped_column(db.String(255), nullable=True)
    description: Mapped[str] = mapped_column(db.Text, nullable=True)
    contractor_id: Mapped[int] = mapped_column(db.Integer, db.ForeignKey("contractors.id"), nullable=False)
    max_daily_appointments: Mapped[int] = mapped_column(db.Integer, nullable=False, default=6)
    
    appointments: Mapped[list["Appointment"]] = relationship("Appointment", back_populates="schedule", cascade="all, delete-orphan", lazy="selectin")
    contractor: Mapped["Contractor"] = relationship("Contractor", back_populates="schedule")
    
    @validates("category")
    def _confirm_category_is_valid(self, key, category: str) -> str:
        found_match = False
        category = category.strip()
        for c in VALID_CATEGORIES:
            c = c.strip()
            if category == c:
                found_match = True
                break
        if found_match:
            return category
        raise ValueError("This category does not match the set ones!")
    
    def get_appointments_for_day(self, day: date) -> list[Appointment]:
        todays_appointments = list()
        for appointment in self.appointments:
            if appointment.start_time.date() == day:
                todays_appointments.append(appointment)
        return todays_appointments

    def check_conflict(self, other: Appointment, exclude: Appointment | None = None) -> bool:
        for appointment in self.appointments:
            if appointment is other or appointment is exclude:
                continue
            if appointment.schedule_id != self.id:
                raise ValueError("This appointment is not apart of the schedule!")
            if (other.overlaps_with_another(appointment) and appointment.status == Status.ACCEPETED):
                return True
        return False
    #Return True if capacity is reached, otherwise False.
    def check_daily_capacity(self, day: date, exclude: Appointment | None = None) -> bool:
        today_appointments = list()
        for appointment in self.get_appointments_for_day(day):
            if appointment is exclude:
                continue
            if appointment.status == Status.ACCEPETED:
                today_appointments.append(appointment) 
        if len(today_appointments) >= self.max_daily_appointments:
            return True
        return False
    
    def can_accept(self, appointment: Appointment):
        if self.check_conflict(appointment) or self.check_daily_capacity(appointment.start_time.date(), exclude=appointment):
            return False
        return True

