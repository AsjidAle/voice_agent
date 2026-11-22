# Google Calendar Integration Guide

> Businesses can connect **several** Google calendars (one per Google account), filled in order or all at once, up to
> their plan's limit. How that works and what you set as the admin: [calendars/README.md](calendars/README.md).
> This page is the one-time Google setup.

This guide walks you through setting up Google Calendar integration so your users can connect their Google Calendars with one click. Once connected:
1. Every appointment booked by the voice or chat assistant is **instantly created in the user's Google Calendar** (including customer name, phone, address, job notes, and conversation link).
2. Any updates to customer details (name, phone, address, etc.) are **automatically updated** on the Google Calendar event.
3. If an appointment is cancelled, the event is **automatically removed** from Google Calendar.
4. The assistant **automatically respects busy events** on their Google Calendar in real-time so double-booking never happens.

---

## What You Need From Google (One-Time Setup)

To allow users to click **"Connect Google Calendar"**, you need to create OAuth 2.0 credentials in the Google Cloud Console.

### Step 1: Create or Select a Google Cloud Project
1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Log in with your Google account.
3. At the top left, click the project dropdown and click **"New Project"**.
4. Name your project (e.g., `Voice Agent Calendar` or `Reyoz Voice Agent`).
5. Click **"Create"** and select the newly created project.

---

### Step 2: Enable the Google Calendar API
1. In the search bar at the top, search for **"Google Calendar API"**.
2. Click on **Google Calendar API** from the Marketplace / API Library results.
3. Click the blue **"Enable"** button.

---

### Step 3: Configure the OAuth Consent Screen
1. In the left navigation menu, go to **APIs & Services** > **OAuth consent screen**.
2. Select **External** (unless you are only using this internally within a Google Workspace organization), then click **Create**.
3. Fill in the **App Information**:
   - **App name**: `Voice Agent` (or your platform brand name).
   - **User support email**: `support@reyoz.com`
   - **App logo** *(optional)*: Upload your company logo.
   - **Application home page**: `https://reyoz.com`
   - **Application privacy policy link**: `https://reyoz.com/legal/privacy`
   - **Application terms of service link**: `https://reyoz.com/legal/terms`
   - **Developer contact email**: `asjid@reyoz.com`
4. Click **Save and Continue**.

#### Scopes:
5. On the **Scopes** page, click **Add or Remove Scopes**.
6. Filter or search for the following scopes and check their boxes:
   - `.../auth/calendar.events` (*View and edit events on all your calendars*)
   - `.../auth/userinfo.email` (*See your primary Google Account email address*)
   - `.../auth/userinfo.profile` (*See your personal info*: the account's name, so each connected calendar is named
     after its person, e.g. "Dave Smith", instead of showing an email address)
   - `openid`
7. Click **Update**, then click **Save and Continue**.

#### Test Users (Important while in Testing mode):
8. On the **Test users** page, click **+ Add Users**.
9. Add the Gmail address(es) you will use for testing (e.g., your personal or business Gmail).
   > **Note**: While your app is in "Testing" status, only users listed under Test Users can authorize the connection.
10. Click **Save and Continue**, then click **Back to Dashboard**.

---

### Step 4: Create OAuth 2.0 Credentials (Client ID & Secret)
1. In the left navigation menu, go to **APIs & Services** > **Credentials**.
2. At the top, click **+ Create Credentials** and select **OAuth client ID**.
3. Under **Application type**, select **Web application**.
4. Set the **Name**: `Voice Agent Web Client`.
5. Under **Authorized JavaScript origins**, click **+ Add URI** and enter:
   - For Production: `https://yourdomain.com` (your live site domain, e.g. `https://reyoz.com`)
   - For Local Testing: `http://localhost:3200`
6. Under **Authorized redirect URIs**, click **+ Add URI** and enter:
   - For Production: `https://yourdomain.com/api/admin/calendar/google/callback`
   - For Local Testing: `http://localhost:3200/api/admin/calendar/google/callback`
7. Click **Create**.
8. A modal will pop up showing your **Client ID** and **Client Secret**.
   - Copy the **Client ID** (looks like: `123456789-abcdefgh.apps.googleusercontent.com`).
   - Copy the **Client Secret** (looks like: `GOCSPX-xxxxxxxxxxxxxxxx`).

---

### Step 5: Add Credentials to Server Environment (`.env`)

Add the copied credentials to your environment variables or `.env` file:

```bash
GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-your-google-client-secret
```

Make sure `PUBLIC_URL` is configured to match your public host:
```bash
# Production:
PUBLIC_URL=https://yourdomain.com

# Local dev:
PUBLIC_URL=http://localhost:3200
```

Restart your server so the new environment variables take effect.

---

## How Users Connect Their Google Calendar

1. Open the dashboard at `/dashboard` (or `/#/calendar`).
2. Go to **Calendar & Bookings** channel.
3. Switch to the **Sync** tab.
4. You will see the **Google Calendar** card at the top.
5. Click **"Connect Google Calendar"**.
6. The user is redirected to Google's standard permission screen:
   - Select their Google account.
   - If in testing mode, Google may show a warning *"Google hasn't verified this app"*; click **Advanced** > **Go to Voice Agent (unsafe)**.
   - Click **Allow / Continue** to grant calendar permissions.
7. Google redirects back to the dashboard.
8. The dashboard displays:
   - Status: **Connected**
   - Account email: e.g. `user@gmail.com`
   - Calendar: `Primary`
   - Real-time 2-way sync enabled!

---

## What Happens When an Appointment is Booked

1. **During a Call or Chat**:
   - The assistant offers free slots based on:
     - Office hours / weekly schedule
     - Pre-existing bookings
     - Real-time busy events on the owner's Google Calendar
   - Once the caller selects a slot, the assistant reserves it immediately.
2. **Push to Google Calendar**:
   - The platform creates an event in the owner's primary Google Calendar:
     - **Title**: `Roof inspection: John Smith`
     - **Time**: Start and end time of the booked appointment
     - **Location**: Customer address and postcode
     - **Description**: Customer contact info, phone, email, job requirements, and a direct link to the conversation transcript.
3. **Dashboard Access**:
   - In **Calendar & Bookings** > **Bookings**, each booking includes an **"Open in Google Calendar"** button linking directly to the Google Calendar event.
4. **Cancellation**:
   - If an appointment is cancelled in the dashboard or by the customer, the platform automatically deletes the corresponding event from Google Calendar.

---

## Publishing the App for General Public Users

While in "Testing" mode, only accounts added to **Test Users** can connect. When you are ready for any user to connect without needing to be manually added to Test Users:

1. In Google Cloud Console, go to **OAuth consent screen**.
2. Click **"Publish App"** under Publishing status.
3. Google will ask for verification since `.../auth/calendar.events` is a sensitive scope.
4. To complete Google verification:
   - Provide a YouTube video link demonstrating clicking "Connect Google Calendar" and showing a booking event created on the calendar.
   - Ensure your privacy policy explicitly explains how calendar data is accessed (only to write booked appointments and read availability to prevent double-booking).
   - Once submitted, Google usually reviews and approves within 2–4 business days.
