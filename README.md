<div align="center">

# Healthlink

**One care journey, five perspectives.**

Explore how patients, coaches, providers, administrators and research teams move through a shared care workspace.

[Try the demo](#try-the-demo) &nbsp; / &nbsp; [Screen gallery](#screen-gallery) &nbsp; / &nbsp; [Architecture](#architecture) &nbsp; / &nbsp; [Run locally](#run-locally) &nbsp; / &nbsp; [Contribute](#contribute)

</div>

> [!IMPORTANT]
> **Synthetic preview.** Use invented data only. The role selector changes navigation and grants no permissions. Authentication, clinical workflows and access controls are still in development. Never use this build for patient care.

## Overview

A patient wants a coach, records a reading and books a follow-up. What should each member of the care team see along the way? Healthlink is building toward that journey, with separate spaces for everyday care and clinical research.

Today you can explore five responsive workspaces, switch between East and West clinics, and see how the app handles an unavailable service. The API checks database readiness. The screens intentionally contain no medical records.

<table>
<tr><th width="26%">Patient &middot; Mobile</th><th>Coach &middot; Desktop</th></tr>
<tr>
<td><img src="docs/screens/patient.png" alt="Patient More menu with Care team, Learn, Trials, Surveys and Profile"></td>
<td><img src="docs/screens/coach.png" alt="Coach queue with desktop sidebar and an empty state"><br><br>
<strong>Try the same task from two perspectives</strong><br>
Open <strong>More &rarr; Care team</strong> as a patient. Switch the role to <strong>Coach</strong> to see the queue. Change the clinic to <strong>West</strong> and watch the workspace reset.
</td>
</tr>
</table>

## Try the demo

**No database or account required.** Use Bash or WSL, Git, Python 3, Node.js 22.16+ and npm. The command below selects the preview branch while the rebuild is under review. After it merges, use `main` if the preview branch has been deleted.

```bash
git clone --depth 1 --single-branch --no-tags --branch feature/08-appointments-reminders \
  https://github.com/yash-ranjan-124/HealthlinkApp.git
cd HealthlinkApp/apps/web
npm ci
npm run stories
python3 -m http.server 6006 --bind 127.0.0.1 --directory dist/stories
```

Python 3 serves the static files. Open [Patient preview](http://127.0.0.1:6006/?path=/story/shell--empty) or [Coach preview](http://127.0.0.1:6006/?path=/story/shell--staff). Use the **Role** menu to change perspectives. Resize the window to move between the bottom bar, compact rail and desktop sidebar.

In Storybook, compare **Loading**, **Error State** and **Denied**. These are fixed examples. To exercise a real retry, [run the API and web app together](#run-locally).

## Assisted review

[Try the local review pilot](docs/assisted-review.md) with synthetic readings. Compare 7 and 30 days, trace a draft to its sources, and review a suggested reply. Drafting is off by default.

| Patient controls | Provider workspace |
| --- | --- |
| ![Temporary sharing request](docs/screens/review-share.png) | ![Cited review and internal decision](docs/screens/assisted-review.png) |

## Research pilot

[Follow a synthetic study](docs/research.md) from a patient interest request through site review, a visit and withdrawal. Explore the separate [aggregate report](docs/screens/study-reports.png).

| Trial discovery | Site review |
| --- | --- |
| ![Trial listings and interest status](docs/screens/trials.png) | ![Eligibility evidence and review](docs/screens/study-visits.png) |

## Learning and clinic operations

[Explore the role-by-role walkthrough](docs/operations.md) to try education, surveys, encounter drafts and restricted review queues.

| Patient survey | Clinic overview |
| --- | --- |
| ![Reviewing a survey response](docs/screens/survey.png) | ![Membership snapshot and audit activity](docs/screens/operations.png) |

## From review to follow-up

[Walk through the synthetic care cycle](docs/care-workflows.md). Review a proposal, record a scheduled item and see a coach follow-up on Today.

| Patient | Care team |
| --- | --- |
| ![Today dashboard](docs/screens/today-care.png) | ![Provider proposal review](docs/screens/provider-review.png) |
| ![Approved schedule](docs/screens/care-plan.png) | ![Coach follow-up](docs/screens/coach-plans.png) |

## Patient and coach inbox

Open **Account > Inbox** to message an assigned coach or reply as a coach. [Try the two-browser walkthrough](docs/inbox.md) to see how retries and access changes work.

<img src="docs/screens/inbox.png" width="320" alt="Synthetic coaching conversation and message composer" />

## Appointments

[Try the calendar](http://127.0.0.1:6006/?path=/story/people--visits) in local Storybook. Review a booking in your time zone, change its time or cancel. See the [scheduling guide](docs/visits.md) for connected setup, double-booking protection and reminder simulation.

| Review a visit | Recover from a booking conflict |
| --- | --- |
| ![Visit purpose, time zone and confirmation](docs/screens/visits.png) | ![Original visit remains confirmed while choosing another time](docs/screens/visit-conflict.png) |

## Readings and review

[Plot a synthetic reading](http://127.0.0.1:6006/?path=/story/people--readings) or [review a task](http://127.0.0.1:6006/?path=/story/people--reviews) in local Storybook. The connected workflow is private by default. A patient can share a measurement with an assigned coach. See the [review walkthrough](docs/readings.md) for worker setup and limitations.

| Patient trend | Coach review |
| --- | --- |
| ![Synthetic reading form and chart](docs/screens/readings.png) | ![Overdue task awaiting acknowledgement](docs/screens/reviews.png) |

## Coach matching and assignments

In local Storybook, [request a coach](http://127.0.0.1:6006/?path=/story/people--directory) or [review a request](http://127.0.0.1:6006/?path=/story/people--coach-queue). Each story resets independently. Follow the [two-session walkthrough](docs/coaching.md) to test the connected API and access revocation.

| Match by condition | Assigned coach view |
| --- | --- |
| ![Patient chooses an approved coach](docs/screens/matching.png) | ![Coach views only the assigned condition](docs/screens/roster.png) |

## Profiles and clinic staff

Try [Health history](http://127.0.0.1:6006/?path=/story/people--history), [Staff directory](http://127.0.0.1:6006/?path=/story/people--directory) or [Invitations](http://127.0.0.1:6006/?path=/story/people--invitations) in your local Storybook. Changes stay in memory. The [connected preview guide](docs/people.md) explains how to use the same screens with PostgreSQL and a synthetic identity provider.

| Patient history | Staff directory | Admin invitations |
| --- | --- | --- |
| ![Editable profile and timeline](docs/screens/history.png) | ![Searchable staff listings](docs/screens/directory.png) | ![Invitation status and revocation](docs/screens/invitations.png) |

## Screen gallery

[Account sign-in](docs/screens/start.png) is available at `/start` in the full app. Read the [provider setup and testing guide](docs/identity.md) to connect a synthetic realm.

Captured from the web build with simulated readiness responses. Select a screenshot to enlarge it.

| Workspace | What to explore |
| --- | --- |
| [Patient](docs/screens/patient.png) | Today, Health, Visits, Inbox and the More menu |
| [Coach](docs/screens/coach.png) | Queue, Patients, Calendar, Inbox and Resources |
| [Provider](docs/screens/provider.png) | Review, Patients, Calendar, Inbox and Research |
| [Admin](docs/screens/admin.png) | Overview, People, Access, Trials, Reports, Settings and Audit |
| [Research](docs/screens/research.png) | Studies, Screening, Visits and Exceptions |

<details>
<summary><strong>See provider, admin, research and recovery screens</strong></summary>

| Provider review | Admin overview |
| --- | --- |
| ![Provider review on a tablet](docs/screens/provider.png) | ![Admin overview with desktop navigation](docs/screens/admin.png) |
| **Research studies** | **Service recovery** |
| ![Research studies workspace](docs/screens/research.png) | ![Service unavailable with a Retry button](docs/screens/retry.png) |

</details>

## Architecture

The browser asks one question on startup. Can the API reach a database at the expected migration revision?

```mermaid
flowchart LR
    UI["React + MUI"] --> Store["Redux Toolkit"]
    Store -->|Axios| Proxy["Vite dev proxy"]
    Proxy -->|GET /health/ready| API["FastAPI"]
    UI -->|Account actions| Auth["FastAPI session routes"]
    Auth -->|Code + PKCE| IdP["Configured identity provider"]
    Auth --> Session
    API --> Session["SQLAlchemy session"]
    Session -->|psycopg| DB[("PostgreSQL")]
    Auth --> Policy["Clinic policy + grant checks"]
    Policy --> People["Profiles, history and clinic staff"]
    People --> Session
    Policy --> Care["Coaching requests and assignments"]
    Care --> Session
    Policy --> Readings["Readings and review tasks"]
    Readings --> Session
    Policy --> Visits["Calendar and reservations"]
    Visits --> Session
    Policy -->|Decision and event| DB
    DB -->|Pending events| Worker["Review and reminder worker"]
    Worker -->|Deduplicated receipt| DB
    Migration["Alembic"] -->|schema changes| DB
    API -.->|OpenAPI schema| Types["Generated TypeScript"]
    Types -.-> Store
```

**At runtime** the [web client](apps/web/src/http.ts) requests readiness through Vite. The [API](apps/api/healthlink/main.py) opens a request-scoped [database session](apps/api/healthlink/platform/db.py) and reads the Alembic revision. A successful response unlocks the empty workspace. A failed check offers **Retry**.

**During development** [contracts.sh](contracts.sh) turns the FastAPI schema into [TypeScript definitions](packages/contracts/api.d.ts). CI regenerates them to catch drift. Storybook renders the [workspace component](apps/web/src/Shell.tsx) independently.

## Run locally

Start at the repository root. From the demo directory, run `cd ../..`. Use Python 3.12+, uv and an **empty disposable PostgreSQL database**. The database role needs permission to create a schema. Keep credentials outside Git.

### 1. Start the API

This example uses a local PostgreSQL socket with an existing developer role. If you already have a disposable database, skip `createdb` and set `DATABASE_URL` for that database using the `postgresql+psycopg` driver.

```bash
createdb healthlink_demo
export DATABASE_URL='postgresql+psycopg:///healthlink_demo'
uv sync --locked
uv run alembic upgrade head
uv run uvicorn healthlink.main:app --app-dir apps/api --no-access-log
```

For the clinic API, use the [isolated role setup](docs/tenancy.md) and switch to a restricted API connection before starting Uvicorn. The demo role selector remains separate from these grants.

### 2. Start the web app

In a second terminal at the repository root, run the following commands. Skip `npm ci` if you already installed the demo dependencies.

```bash
cd apps/web
npm ci
npm run dev
```

Open [Healthlink](http://localhost:5173) and [interactive API docs](http://127.0.0.1:8000/docs). Vite forwards health requests to port 8000.

### 3. Check the connection

```bash
curl -i http://127.0.0.1:8000/health/live
curl -i http://127.0.0.1:8000/health/ready
```

| Endpoint | Expected result | If it fails |
| --- | --- | --- |
| `/health/live` | `200 {"status":"ok"}` when FastAPI responds | Check the API terminal and port 8000. |
| `/health/ready` | `200 {"status":"ok"}` at revision `0012` | For `503`, check the database URL, connectivity and `uv run alembic current`. |

**Try recovery.** Stop Uvicorn and reload the web app. Wait for **Service unavailable**, restart Uvicorn in the same terminal and select **Retry**. The empty workspace should return.

## Roadmap

| Stage | Scope | Status |
| --- | --- | --- |
| Foundation | Synthetic fixtures, role navigation, health checks, migrations and CI | Available in this preview |
| [Identity preview](docs/identity.md) | Hosted login, verified contact, staff MFA claim checks and revocable sessions | Requires a configured provider |
| [Clinic access](docs/tenancy.md) | Scoped grants, two-admin approval, decision audit and local worker receipts | API preview |
| [People](docs/people.md) | Profile editing, condition history, credentialed directory and invitation records | Synthetic preview |
| [Care coordination](docs/coaching.md) | Matching, requests, coach roster and ending access | Synthetic preview |
| [Monitoring](docs/readings.md) | Readings, corrections, trend charts and review tasks | Synthetic review-all demo |
| [Scheduling](docs/visits.md) | Booking, rescheduling, cancellation and local reminders | Synthetic preview |
| Operations and research | Reporting, privacy workflows, study enrollment, visits and exports | Planned |
| Clinical AI | Evidence review and human oversight | Requires separate validation |

## Contribute

Read the [engineering rules](Agent.md) for backend and frontend SOLID design, SQLAlchemy usage and verification.

Start with the [developer guide](docs/development.md), [theme](apps/web/src/design-system/theme.ts), [component stories](apps/web/src/Shell.stories.tsx) or [synthetic fixtures](tests/fixtures/pilot.json). Fixtures are test inputs. They do not create accounts.

For UI changes, include the role, viewport, keyboard steps and synthetic screenshots in your pull request. For API changes, include tests, regenerated contracts and any migration or rollback steps.

> [!WARNING]
> Legacy history contains sensitive material. Keep clones shallow, never run the old server and avoid publishing Git archives, credentials or personal data. Read the [retirement decision and release gates](docs/adr/0001-baseline.md) before working with historical versions.
