# Calendars and bookings: how it works

This page explains how the assistant decides when it can book an appointment, where the booking goes, and what you
control as the platform admin. Google's one-time setup (Client ID and secret) is in
[../google-calendar.md](../google-calendar.md).

---

## 1. The three things in the system

| Thing | What it is | Who sets it |
|---|---|---|
| **Availability** | The hours a business takes bookings, its time off, and its booking rules (appointment length, travel gap, notice, bookings per day) | The business, under **Calendar & bookings → Availability / Booking rules** |
| **Calendars** | Where bookings are written and where busy times are read from: **Google calendars** (connected with one click), an **iCal address** from Outlook or Apple (read only), and the **bookings feed** (a private address any calendar app can subscribe to) | The business, under **Calendar & bookings → Calendars** |
| **Bookings** | The appointments the assistant makes in chat and on calls. Each one is saved in Reyoz and copied into the business's Google calendar(s) | The assistant; the business can cancel one under **Bookings** |

Reyoz is always the record of every booking. Google calendars are where the business *sees* them, and where its own
events block time.

---

## 2. One calendar or several

A business can connect **several Google calendars**, one per Google account, for example the owner and each crew
leader. They're in **priority order**: the first is the **primary**, then the 2nd, the 3rd, and so on. The business
reorders them with the arrows, names them ("Crew 2 (Mike)"), and switches each one **on or off**. A new calendar is
named after the Google account's owner ("Dave Smith"), or from its email when Google gives no name
(dave.smith@… → "Dave Smith"). The email is shown under the name and can't be edited; clearing the name goes back
to the account's name.

How many it can connect is set by **you**, per plan, with an override for any single business (section 4).

### The two ways to use several calendars

The business picks one on the Calendars tab:

**Fill in order** (the default): *each calendar is a separate team or crew.*
- A booking goes into the **primary** calendar if it's free at that time.
- If the primary is taken at that time (a booking or one of its own events), the booking goes into the **2nd**, then
  the **3rd**, and so on.
- So the same time can be booked **once per calendar**. With 3 calendars, three customers can each book 8–9am on Monday.
- The time is only "full" when every calendar is busy then.
- "Most bookings per day" counts **per calendar** (4 a day with 3 calendars = up to 12 a day).

**Same booking in every calendar:** *one team, several diaries* (e.g. the owner's work and personal calendars).
- A time is offered only when **every** calendar is free.
- Each booking is added to **all** of them.
- The same time can be booked **once**.

### Example: 8–9am on Monday, three calendars, "Fill in order"

| Booking | Primary (Dave) | 2nd (Mike) | 3rd (Sam) | Result |
|---|---|---|---|---|
| 1st customer picks 8am | free → **booked here** | | | In Dave's calendar |
| 2nd customer picks 8am | busy | free → **booked here** | | In Mike's calendar |
| 3rd customer picks 8am | busy | busy | free → **booked here** | In Sam's calendar |
| 4th customer | busy | busy | busy | 8am isn't offered any more |

If Dave already had a dentist appointment at 8am in his Google calendar, the 1st customer would go straight to Mike.

### What blocks time for everyone

Time off, the business's iCal calendar (Outlook/Apple), and bookings made before several calendars were connected
block **every** calendar.

### On / off, and plan limits

- **Off**: the calendar isn't read and gets no new bookings. Its existing bookings stay in it.
- If a business is **over its plan's limit** (after a downgrade, or you lowered the limit), only the first switched-on
  calendars up to the limit are used; the rest show **"Over your plan"** until one is removed or switched off.
- **Remove**: disconnects it and revokes our access. Bookings already in it stay there.
- If Google access is removed from the Google side, the calendar shows **"Reconnect"** and isn't used until it is.

### Safety

- A calendar we can't read is never treated as free. With "Fill in order", bookings go into the calendars that can
  be read. With "Same booking in every calendar", no time is offered until it can be read again (the last good copy
  is trusted for up to 6 hours).
- Before confirming, the times are checked again, and the database refuses two bookings at the same time in the same
  calendar, so two customers can't grab the same slot.

---

## 3. What the business sees

**Calendar & bookings**, tabs in this order: **Availability · Calendars · Bookings · Next 14 days · Booking rules**.

- The top card always shows where bookings go ("2 Google calendars · filled in order", or "No calendar connected")
  with a **Manage / Connect** button straight to the Calendars tab.
- **Calendars**: the Google calendars (connect, name, order, on/off, test, remove), the choice of mode, the iCal
  address and the bookings feed.
- **Bookings** and **Next 14 days** show which calendar each booking went into when there's more than one.
- The owner's booking email says which calendar it was added to.

---

## 4. What you set as the platform admin

**Per plan:** **Platform → Plans → Edit → Google calendars (empty = 1)**. Suggested (filled in automatically on plans
that didn't have it yet; change them any time):

| Plan | Google calendars |
|---|---|
| Starter | 1 |
| Pro | 2 |
| Business | 5 |
| Enterprise | 20 |

The pricing page shows it on each plan with booking ("2 Google calendars, filled in order").

**For one business** (a premium customer, a trial, a favour): **Platform → Organisations → open it → Overrides →
Google calendars**. Type a number; it replaces the plan's limit for that business only. Leave it empty to follow the
plan.

The most any business can have is 20.

Calendar booking itself is the **"Calendar booking"** feature on the plan (or added as a feature override).

---

## 5. Technical notes

- Data: `tenant.google_calendars` (list, priority order) and `tenant.calendar.calendar_mode` (`order` | `all`).
  Bookings carry `resource` (the calendar a booking was assigned to in "order" mode, empty otherwise),
  `calendar_ids` and `google_events {calendar id: {id, link}}`.
- Unique index `one_booking_per_time_and_calendar` on (tenant, start, resource) for confirmed bookings.
- Businesses connected before this change are moved to the list automatically on start-up
  (`google_calendar.migrate_legacy`).
- Busy times come from Google's `events.list` (covered by the `calendar.events` scope already approved). Transparent
  ("free") events, cancelled events and invitations the person declined don't block time.
- Each connection is one Google account's main calendar. Picking other calendars inside one Google account (e.g. a
  shared "Crew B" calendar) needs the extra `calendar.calendarlist.readonly` scope and a Google re-verification; it's
  a possible next step.
- Code: `app/google_calendar.py` (connections, busy times, events), `app/booking.py` (availability and assignment),
  `app/api/calendar.py` (endpoints), the Calendars tab in `static/admin/app.js` (`drawCalendars`).
