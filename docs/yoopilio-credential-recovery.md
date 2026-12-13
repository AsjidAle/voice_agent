# Recovering my old Twilio credentials from the YOOPILIO app (rooted Android, over USB)

## Context and authorization

This is a **self-recovery** task. Everything below concerns my own property:

- **My own device** — a rooted Android phone I own and physically control.
- **My own app data** — the YOOPILIO app, into which *I* previously typed *my own* Twilio
  account keys.
- **My own Twilio account** — an older Twilio account I still own but have lost web-console
  access to. I still get SMS/notification traffic for its numbers, which confirms the
  credentials are live and stored inside YOOPILIO's app data.

**Goal:** read the Twilio **Account SID** and **Auth Token** (and any API Key SID/secret)
that YOOPILIO has stored on-device, so I can present them to **Twilio Support as
proof of ownership** and regain console access to the old account.

**Why extraction, not just "log in":** API credentials (SID + Auth Token) are *not* the
console login (email + password + 2FA). You cannot use them to sign into the website. Their
value here is as **proof of ownership** — Twilio Support uses the Account SID to identify the
account and the Auth Token / API key as evidence it's really yours, then runs their account
recovery process.

> This runbook is written to be handed to a coding agent (e.g. Antigravity, Cursor, Claude
> Code) running on the **same Mac** the phone is plugged into. It assumes the operator is the
> device owner. Do **not** run it against a device you do not own.

---

## What you need

- A **Mac** (these commands are written for macOS; Linux is identical, Windows differs only
  in paths).
- `adb` (Android Debug Bridge). On this Mac it's already installed at:
  `/opt/homebrew/share/android-commandlinetools/platform-tools/adb`
  - If `adb` isn't on PATH, either add that folder to PATH or call it by full path.
  - To install from scratch: `brew install --cask android-platform-tools`.
- The **rooted** Android phone and a **USB data cable** (not a charge-only cable).

---

## Phase 0 — Prepare the phone (do this on the phone, once)

1. **Enable Developer options:** Settings → About phone → tap **Build number** 7 times until
   it says "You are now a developer."
2. **Enable USB debugging:** Settings → System → Developer options → turn on **USB debugging**.
3. **Enable root for ADB** (wording varies by ROM): in Developer options look for
   **"Rooted debugging"** / **"ADB root"**, or rely on `adb root` in Phase 2. On Magisk-rooted
   phones, `adb root` may be denied by the stock `adbd`; if so, use the **Magisk `su`** path
   shown in Phase 3 (Option B).
4. **Plug the phone into the Mac.** On the phone, a dialog "Allow USB debugging?" appears —
   tap **Allow** (tick "Always allow from this computer").

---

## Phase 1 — Confirm the device is connected

```sh
adb devices
```

Expected:

```
List of devices attached
<serial>	device
```

- `device` → good, proceed.
- `unauthorized` → you didn't tap **Allow** on the phone. Unplug/replug, watch the phone,
  tap Allow.
- empty list → bad cable (charge-only), USB debugging off, or no driver. Try another cable/port.

---

## Phase 2 — Get root on the adb shell

```sh
adb root
```

Expected: `restarting adbd as root` (or `adbd is already running as root`).

Verify:

```sh
adb shell id
```

- `uid=0(root)` → full root; use **Option A** in Phase 4.
- `uid=2000(shell)` → `adb root` was refused by the ROM (common on Magisk). Root is still
  reachable through `su`; use **Option B** in Phase 4.

---

## Phase 3 — Find YOOPILIO's package name

The app's stored data lives under `/data/data/<package>/`. Find the package:

```sh
adb shell pm list packages | grep -i -E 'yoop|twil'
```

If nothing matches `yoop`, list everything and eyeball it:

```sh
adb shell pm list packages | sort
```

Note the exact value after `package:` — e.g. `package:com.yoopilio.app` → the package is
`com.yoopilio.app`. **Use your real value everywhere below in place of `<PKG>`.**

Confirm the data directory exists:

```sh
# Option A (adb is root):
adb shell ls -la /data/data/<PKG>

# Option B (root via su):
adb shell "su -c 'ls -la /data/data/<PKG>'"
```

You're looking for `shared_prefs/` and `databases/` subfolders — that's where Android apps
keep config and local storage.

---

## Phase 4 — Dump the app's stored data

Twilio credentials in an app are almost always in one of:
`shared_prefs/*.xml`, a SQLite DB under `databases/`, or a `files/` JSON/config file.

### Option A — adb shell is root (`uid=0`)

Copy the whole app data dir to the Mac for offline searching:

```sh
# make a local working folder in the scratchpad (not the project)
mkdir -p ~/yoopilio-dump && cd ~/yoopilio-dump

# pull everything (root adb can read /data/data directly)
adb pull /data/data/<PKG> ./<PKG>
```

If `adb pull` can't read some files even as root (SELinux), stage them into a world-readable
spot first, then pull:

```sh
adb shell "cp -a /data/data/<PKG> /data/local/tmp/ydump && chmod -R a+rX /data/local/tmp/ydump"
adb pull /data/local/tmp/ydump ./<PKG>
adb shell "rm -rf /data/local/tmp/ydump"     # clean up on device
```

### Option B — root via `su` (adb shell is `uid=2000`)

Stage into `/data/local/tmp` (which the plain `shell` user can read), then pull:

```sh
mkdir -p ~/yoopilio-dump && cd ~/yoopilio-dump
adb shell "su -c 'cp -a /data/data/<PKG> /data/local/tmp/ydump && chmod -R a+rX /data/local/tmp/ydump && chown -R shell:shell /data/local/tmp/ydump'"
adb pull /data/local/tmp/ydump ./<PKG>
adb shell "su -c 'rm -rf /data/local/tmp/ydump'"
```

---

## Phase 5 — Search the dump for Twilio credentials

Twilio identifiers have fixed, recognizable shapes:

| What | Pattern | Regex |
|---|---|---|
| Account SID | `AC` + 32 hex chars | `AC[0-9a-fA-F]{32}` |
| API Key SID | `SK` + 32 hex chars | `SK[0-9a-fA-F]{32}` |
| Auth Token / API Key secret | 32 hex chars (often near the SID) | `[0-9a-fA-F]{32}` |
| Messaging Service SID | `MG` + 32 hex | `MG[0-9a-fA-F]{32}` |
| Phone number | E.164 | `\+[1-9][0-9]{6,14}` |

Search the whole dump on the Mac:

```sh
cd ~/yoopilio-dump

# Account SID + API Key SID (the high-value anchors)
grep -rEoa 'AC[0-9a-fA-F]{32}|SK[0-9a-fA-F]{32}|MG[0-9a-fA-F]{32}' . | sort -u

# Anything token-shaped (32-hex) — review by hand, there will be false positives
grep -rEoa '[0-9a-fA-F]{32}' . | sort -u

# Keyword sweep in case values are labeled
grep -ria -E 'twilio|account[_-]?sid|auth[_-]?token|api[_-]?key|accountSid|authToken' . | sort -u
```

### Reading SQLite databases

If the creds are in a `.db` file rather than XML:

```sh
# list the dbs
ls -la ~/yoopilio-dump/<PKG>/databases/

# dump a db to text and grep it (needs sqlite3 — preinstalled on macOS)
sqlite3 ~/yoopilio-dump/<PKG>/databases/<name>.db .dump > /tmp/ydb.sql
grep -Eoa 'AC[0-9a-fA-F]{32}|SK[0-9a-fA-F]{32}' /tmp/ydb.sql | sort -u
# inspect tables if nothing obvious:
sqlite3 ~/yoopilio-dump/<PKG>/databases/<name>.db ".tables"
```

(If a DB uses **SQLCipher/encryption**, `.dump` fails with "file is not a database" — see
the Encryption note below.)

### The shared_prefs case (most common)

```sh
cat ~/yoopilio-dump/<PKG>/shared_prefs/*.xml
```

You'll see entries like:

```xml
<string name="twilio_account_sid">ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx</string>
<string name="twilio_auth_token">xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx</string>
```

The **old** account is the one whose SID you no longer recognize / can't log into. If YOOPILIO
kept both the old and new config, you may see **two** SIDs — the old one is your target. Cross-
check against the phone numbers you're still getting notifications for.

---

## If the credentials are encrypted

Some apps wrap secrets with **Android Keystore** (EncryptedSharedPreferences) or **SQLCipher**.
Symptoms: the XML value is base64 gibberish, or `sqlite3 .dump` errors.

- **Account SID is almost always readable anyway** (it's an identifier, not a secret) — and the
  SID alone is often enough for Twilio Support to find the account and start recovery.
- EncryptedSharedPreferences keys are bound to the Keystore and generally **cannot be decrypted
  off-device**. On a rooted phone you can instead read the value *while the app is running* by
  hooking it (Frida) or by reading the app's heap — that's a bigger task; only pursue it if the
  SID + your identity proof isn't enough for Support.
- Do **not** burn time fighting encryption first. Get the SID, try Twilio Support, and only
  escalate to runtime extraction if they ask for the token specifically.

---

## Phase 6 — Use the credentials (the actual goal)

1. Open **https://help.twilio.com/** → contact support / submit a request, or
   **https://console.twilio.com/** "forgot access / recover account" flow.
2. Give them the **Account SID** (`AC…`) as the account identifier.
3. Offer the **Auth Token** or **API Key SID** as proof of ownership, plus the phone numbers on
   the account and the original signup email if you have it.
4. Ask them to restore console/login access (email reset + 2FA reset) to the account tied to
   that SID.

> Optional sanity check that the creds are live (read-only, costs nothing): fetch the account
> record via the REST API. This proves the SID+token are valid before you contact Support.
> ```sh
> curl -s -u 'AC...:<authtoken>' \
>   https://api.twilio.com/2010-04-01/Accounts/AC....json | python3 -m json.tool
> ```
> A `200` with the account's `friendly_name` = the creds work. A `401` = wrong token.

---

## Phase 7 — Clean up (do this when finished)

```sh
# remove the local dump once you've recorded the SID/token somewhere safe
rm -rf ~/yoopilio-dump /tmp/ydb.sql

# restart adbd as the normal (non-root) user
adb unroot

# optional: turn USB debugging back off on the phone (Developer options)
```

**Handling the secrets:** the Auth Token is a live credential. Keep it only where you need it
(your password manager / the Support ticket). Don't paste it into shared chats, commit it to
git, or send it to any third-party service. **Once you're back into the account, rotate the
Auth Token** in the Twilio console so the old copy stored in YOOPILIO is dead.

---

## Quick reference — the whole flow in one block

```sh
ADB=/opt/homebrew/share/android-commandlinetools/platform-tools/adb   # or just: adb
$ADB devices                                   # confirm "device"
$ADB root && $ADB shell id                     # want uid=0; if uid=2000 use su path
$ADB shell pm list packages | grep -i yoop     # find <PKG>
mkdir -p ~/yoopilio-dump && cd ~/yoopilio-dump
$ADB shell "su -c 'cp -a /data/data/<PKG> /data/local/tmp/ydump && chmod -R a+rX /data/local/tmp/ydump && chown -R shell:shell /data/local/tmp/ydump'"
$ADB pull /data/local/tmp/ydump ./dump
$ADB shell "su -c 'rm -rf /data/local/tmp/ydump'"
grep -rEoa 'AC[0-9a-fA-F]{32}|SK[0-9a-fA-F]{32}' ./dump | sort -u
grep -ria -E 'twilio|authToken|account[_-]?sid' ./dump | sort -u
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `adb devices` empty | charge-only cable / debugging off | use a data cable; re-check Developer options |
| device shows `unauthorized` | Allow prompt not accepted | replug, tap **Allow** on phone |
| `adb root` → `adbd cannot run as root in production builds` | stock adbd won't elevate (Magisk) | use the `su -c '…'` (Option B) path |
| `adb pull` → `Permission denied` on some files | SELinux | stage via `/data/local/tmp` with `chmod a+rX` first |
| `sqlite3 .dump` → "file is not a database" | SQLCipher-encrypted DB | see **If the credentials are encrypted** |
| XML value is base64 noise | EncryptedSharedPreferences | SID likely still readable; rely on SID for Support, or Frida for the token |
| Two `AC…` SIDs found | old + new config both stored | the unfamiliar SID (matching the numbers you still get alerts for) is the old account |
