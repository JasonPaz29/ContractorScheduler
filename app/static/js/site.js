/* Add form feedback, password visibility, calendar navigation, and appointment filters. */

"use strict";

(() => {
  const today = new Date();
  document.querySelectorAll("[data-today-month]").forEach((element) => {
    element.textContent = today.toLocaleDateString("en-US", { month: "short" });
  });
  document.querySelectorAll("[data-today-number]").forEach((element) => {
    element.textContent = String(today.getDate());
  });

  document.querySelectorAll("[data-password-toggle]").forEach((toggle) => {
    toggle.addEventListener("click", () => {
      const input = document.getElementById(toggle.dataset.passwordToggle);
      const showing = input.type === "password";
      input.type = showing ? "text" : "password";
      toggle.textContent = showing ? "Hide" : "Show";
      toggle.setAttribute("aria-pressed", String(showing));
      toggle.setAttribute("aria-label", showing ? "Hide password" : "Show password");
    });
  });

  document.querySelectorAll("[data-account-form], [data-appointment-form], [data-action-form]").forEach((form) => {
    const button = form.querySelector("[type=submit]");
    const defaultContent = button.cloneNode(true);
    const restore = () => {
      button.disabled = false;
      button.replaceChildren(...Array.from(defaultContent.childNodes, (node) => node.cloneNode(true)));
      form.removeAttribute("aria-busy");
    };
    window.addEventListener("pageshow", restore);
    form.addEventListener("submit", (event) => {
      let firstInvalid = null;
      form.querySelectorAll("input[required]").forEach((input) => {
        const error = document.getElementById(`${input.id}-error`);
        if (!input.value.trim()) {
          if (error) error.hidden = false;
          input.setAttribute("aria-invalid", "true");
          firstInvalid ??= input;
        }
      });
      if (firstInvalid) {
        event.preventDefault();
        firstInvalid.focus();
        return;
      }
      if (form.matches("[data-appointment-form], [data-time-range-form]")) {
        const start = form.elements.namedItem("start_time");
        const end = form.elements.namedItem("end_time");
        const error = form.querySelector("[data-time-error]");
        if (end.value <= start.value) {
          event.preventDefault();
          error.textContent = "Choose an end time after the start time.";
          error.hidden = false;
          end.setAttribute("aria-invalid", "true");
          end.focus();
          return;
        }
      }
      if (event.defaultPrevented) return;
      form.setAttribute("aria-busy", "true");
      button.textContent = form.dataset.submittingLabel;
      button.disabled = true;
    });
    form.querySelectorAll("input").forEach((input) => {
      input.addEventListener("input", () => {
        input.removeAttribute("aria-invalid");
        const error = document.getElementById(`${input.id}-error`);
        if (error) error.hidden = true;
        const timeError = form.querySelector("[data-time-error]");
        if (timeError) timeError.hidden = true;
        form.querySelectorAll('[aria-invalid="true"]').forEach((field) => field.removeAttribute("aria-invalid"));
      });
    });
  });

  document.querySelectorAll("[data-close-action]").forEach((button) => {
    button.addEventListener("click", () => {
      const details = button.closest("details");
      details.open = false;
      details.querySelector("summary").focus();
    });
  });

  const localKey = (date) => [date.getFullYear(), String(date.getMonth() + 1).padStart(2, "0"), String(date.getDate()).padStart(2, "0")].join("-");
  const parseDay = (key) => new Date(`${key}T12:00:00`);
  const timeLabel = (date) => date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }).replace(":00", "");
  const statusLabel = (status) => ({ ACCEPETED: "Confirmed", PENDING: "Awaiting reply", REJECTED: "Not accepted", CANCELED: "Canceled" }[status] ?? "Status unavailable");
  const statusClass = (status) => status === "ACCEPETED" ? "status-confirmed" : status === "PENDING" ? "status-pending" : "status-closed";

  document.querySelectorAll("[data-schedule-calendar]").forEach((calendar) => {
    const source = calendar.querySelector("[data-calendar-source]");
    const events = Array.from(source.querySelectorAll("[data-start]")).map((item) => ({
      start: new Date(item.dataset.start),
      end: new Date(item.dataset.end),
      name: item.dataset.name ?? "",
      status: item.dataset.status ?? "ACCEPETED",
      manageHref: item.dataset.manageHref ?? "",
      repeatDays: { DAILY: 1, WEEKLY: 7 }[item.dataset.repeat] ?? 0,
    })).filter((event) => event.start < event.end);
    const grid = calendar.querySelector("[data-calendar-grid]");
    const heading = calendar.querySelector("[data-month-label]");
    const dayLabel = calendar.querySelector("[data-selected-day]");
    const daySubtitle = calendar.querySelector("[data-day-subtitle]");
    const agenda = calendar.querySelector("[data-agenda-list]");
    const empty = calendar.querySelector("[data-agenda-empty]");
    const picker = calendar.querySelector("[data-date-picker]");
    const announcement = calendar.querySelector("[data-calendar-announcement]");
    const mode = calendar.dataset.scheduleCalendar;
    let selected = new Date(today.getFullYear(), today.getMonth(), today.getDate(), 12);
    let month = new Date(selected.getFullYear(), selected.getMonth(), 1, 12);

    const dayStart = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate());
    const dayNumber = (date) => Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86400000;
    const addDays = (date, days) => {
      const shifted = new Date(date);
      shifted.setDate(shifted.getDate() + days);
      return shifted;
    };

    // Include every interval that overlaps the selected calendar day.
    const onDay = (date) => {
      const begin = dayStart(date);
      const end = addDays(begin, 1);
      const dayEvents = [];
      for (const event of events) {
        if (!event.repeatDays) {
          if (event.start < end && event.end > begin) dayEvents.push(event);
          continue;
        }

        // Skip earlier repeats, keeping one that might end on the selected day.
        const daysSinceFirstEnd = dayNumber(begin) - dayNumber(event.end);
        const firstRepeat = Math.max(0, Math.floor(daysSinceFirstEnd / event.repeatDays));
        for (let offset = firstRepeat * event.repeatDays; ; offset += event.repeatDays) {
          const start = addDays(event.start, offset);
          if (!(start < end)) break;
          const finish = addDays(event.end, offset);
          if (finish > begin) dayEvents.push({ ...event, start, end: finish });
        }
      }
      return dayEvents.sort((a, b) => a.start - b.start);
    };

    const describeDay = (dayEvents) => {
      if (mode === "contractor") {
        const count = dayEvents.length;
        return `${count} ${count === 1 ? "appointment" : "appointments"}`;
      }
      const breaks = dayEvents.filter((event) => event.status === "BREAK").length;
      const bookings = dayEvents.length - breaks;
      return [
        bookings && `${bookings} ${bookings === 1 ? "booked time" : "booked times"}`,
        breaks && `${breaks} ${breaks === 1 ? "unavailable period" : "unavailable periods"}`,
      ].filter(Boolean).join(", ") || "No bookings or breaks listed";
    };

    const showAgenda = () => {
      const selectedEvents = onDay(selected);
      const begin = dayStart(selected);
      const end = addDays(begin, 1);
      dayLabel.textContent = selected.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" });
      daySubtitle.textContent = mode === "customer" ? "Booked and unavailable times" : "Appointments for this day";
      picker.value = localKey(selected);
      agenda.replaceChildren();
      for (const event of selectedEvents) {
        const isBreak = event.status === "BREAK";
        const row = document.createElement("li");
        row.className = "agenda-item";
        const detail = document.createElement("div");
        const time = document.createElement("p");
        time.className = "agenda-time";
        time.textContent = isBreak && event.start <= begin && event.end >= end
          ? "All day"
          : `${timeLabel(event.start)} – ${timeLabel(event.end)}`;
        detail.append(time);
        if (mode === "contractor" && event.name) {
          const name = document.createElement("p");
          name.className = "agenda-name";
          name.textContent = event.name;
          detail.append(name);
        }
        if (mode === "contractor" && event.manageHref.startsWith("#contractor-appointment-")) {
          const manage = document.createElement("a");
          manage.className = "text-link";
          manage.href = event.manageHref;
          manage.textContent = "Manage appointment";
          detail.append(manage);
        }
        if (localKey(event.start) !== localKey(event.end)) {
          const dates = document.createElement("p");
          dates.className = "agenda-extra";
          dates.textContent = `${event.start.toLocaleDateString("en-US", { month: "short", day: "numeric" })} – ${event.end.toLocaleDateString("en-US", { month: "short", day: "numeric" })}`;
          detail.append(dates);
        }
        const status = document.createElement("span");
        status.className = `status ${isBreak ? "status-unavailable" : statusClass(event.status)}`;
        status.textContent = isBreak ? "Unavailable" : mode === "customer" ? "Booked" : statusLabel(event.status);
        row.append(detail, status);
        agenda.append(row);
      }
      empty.hidden = selectedEvents.length > 0;
      announcement.textContent = `${dayLabel.textContent}. ${describeDay(selectedEvents)}.`;
    };

    const render = () => {
      heading.textContent = month.toLocaleDateString("en-US", { month: "long", year: "numeric" });
      grid.replaceChildren();
      const offset = (month.getDay() + 6) % 7;
      const days = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
      const cellCount = Math.ceil((offset + days) / 7) * 7;
      for (let index = 0; index < cellCount; index += 1) {
        const date = new Date(month.getFullYear(), month.getMonth(), index - offset + 1, 12);
        const dayEvents = onDay(date);
        const button = document.createElement("button");
        button.type = "button";
        button.className = "calendar-day";
        button.dataset.day = localKey(date);
        button.textContent = String(date.getDate());
        const isToday = localKey(date) === localKey(today);
        button.classList.toggle("is-outside", date.getMonth() !== month.getMonth());
        button.classList.toggle("is-today", isToday);
        button.classList.toggle("has-events", dayEvents.some((event) => event.status !== "BREAK"));
        button.classList.toggle("has-breaks", dayEvents.some((event) => event.status === "BREAK"));
        button.setAttribute("aria-pressed", String(localKey(date) === localKey(selected)));
        button.tabIndex = localKey(date) === localKey(selected) ? 0 : -1;
        button.setAttribute("aria-label", `${date.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" })}${isToday ? ", today" : ""}${dayEvents.length ? `, ${describeDay(dayEvents)}` : ""}`);
        button.addEventListener("click", () => {
          selected = date;
          if (date.getMonth() !== month.getMonth()) month = new Date(date.getFullYear(), date.getMonth(), 1, 12);
          render();
          grid.querySelector(`[data-day="${localKey(selected)}"]`)?.focus({ preventScroll: true });
        });
        button.addEventListener("keydown", (event) => {
          const increments = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
          if (!(event.key in increments)) return;
          event.preventDefault();
          selected = new Date(date);
          selected.setDate(selected.getDate() + increments[event.key]);
          month = new Date(selected.getFullYear(), selected.getMonth(), 1, 12);
          render();
          grid.querySelector(`[data-day="${localKey(selected)}"]`)?.focus({ preventScroll: true });
        });
        grid.append(button);
      }
      showAgenda();
    };

    calendar.querySelectorAll("[data-month-step]").forEach((button) => {
      button.addEventListener("click", () => {
        month = new Date(month.getFullYear(), month.getMonth() + Number(button.dataset.monthStep), 1, 12);
        selected = new Date(month);
        render();
      });
    });
    calendar.querySelector("[data-calendar-today]").addEventListener("click", () => {
      selected = new Date(today.getFullYear(), today.getMonth(), today.getDate(), 12);
      month = new Date(selected.getFullYear(), selected.getMonth(), 1, 12);
      render();
    });
    picker.addEventListener("change", () => {
      const date = parseDay(picker.value);
      if (Number.isNaN(date.getTime())) return;
      selected = date;
      month = new Date(date.getFullYear(), date.getMonth(), 1, 12);
      render();
    });
    source.hidden = true;
    calendar.querySelector("[data-calendar-ui]").hidden = false;
    render();
  });

  document.querySelectorAll("[data-filter-section]").forEach((section) => {
    const buttons = section.querySelectorAll("[data-appointment-filter]");
    const rows = section.querySelectorAll("[data-appointment-status]");
    const empty = section.querySelector("[data-filter-empty]");
    const announcement = section.querySelector("[data-filter-announcement]");
    buttons.forEach((button) => {
      button.addEventListener("click", () => {
        const filter = button.dataset.appointmentFilter;
        let visible = 0;
        rows.forEach((row) => {
          const status = row.dataset.appointmentStatus;
          const matches = filter === "all" || status === filter || (filter === "closed" && ["REJECTED", "CANCELED"].includes(status));
          row.hidden = !matches;
          if (matches) visible += 1;
        });
        buttons.forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
        empty.hidden = visible > 0;
        announcement.textContent = `${visible} appointments shown. Filter: ${button.textContent.trim()}.`;
      });
    });
  });
})();
