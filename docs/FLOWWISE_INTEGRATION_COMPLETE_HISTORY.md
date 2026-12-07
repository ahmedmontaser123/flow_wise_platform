# FlowWise Frontend–Backend Integration: Complete Available History

> **Scope and evidence note.** This is a reconstruction from the current worktree,
> the available local conversation/session records, recorded file-edit events,
> the repository’s reachable Git history, and read-only database inspection.
> It does not claim to recover source snapshots that are no longer in Git or
> attachments whose contents are not available in the current record. Where
> exact historical code or attribution cannot be established, the report says
> so explicitly.

## Table of contents

1. [Executive overview and evidence](#1-executive-overview-and-evidence)
2. [Chronological phases](#2-chronological-phases)
3. [Frontend file inventory](#3-frontend-file-inventory)
4. [Backend file inventory](#4-backend-file-inventory)
5. [Frontend integration details](#5-frontend-integration-details)
6. [Backend routes and contracts](#6-backend-routes-and-contracts)
7. [Job requirements and responsibilities](#7-job-requirements-and-responsibilities)
8. [Candidate application and snapshot history](#8-candidate-application-and-snapshot-history)
9. [Models, schemas, and JSON contracts](#9-models-schemas-and-json-contracts)
10. [Alembic migration history](#10-alembic-migration-history)
11. [Database state and integrity](#11-database-state-and-integrity)
12. [Bug and mismatch history](#12-bug-and-mismatch-history)
13. [Testing and verification](#13-testing-and-verification)
14. [Git state and change attribution](#14-git-state-and-change-attribution)
15. [Frontend–backend mapping](#15-frontend-backend-mapping)
16. [Current-state assessment and next step](#16-current-state-assessment-and-next-step)
17. [Historical details not recoverable](#17-historical-details-not-recoverable)

---

## 1. Executive overview and evidence

### 1.1 What this history covers

The available history starts with project-running and API-understanding questions
on **2026-11-19**, followed by a public candidate application / CV-parsing
implementation, a job application-link request, and later the HR front-end
integration. The approved Phase 1 job-requirements/manual-application work took
place on **2026-11-26**. Candidate JSON snapshots, education-schema correction,
and the approved database migration followed on **2026-11-28**.

The principal change in the final candidate workflow is that the earlier
staged-CV/parse/review approach was superseded by a direct, manually reviewed
candidate form that submits one JSON `candidate_data` part and one `cv_file`
part. Each newly created application stores the validated submitted values in
`applications.candidate_snapshot`. Existing candidate profiles are not used to
reconstruct historical snapshots.

Job requirements now travel through the HR posting API in
`JobRequirement.schema_definition` JSONB. `jobs.location` and
`jobs.experience_level` remain their own database values. Conflicted jobs with
multiple requirement rows are not resolved by selecting the first row; the
active service/read paths report conflicts instead.

### 1.2 Evidence sources and confidence

Evidence consulted:

- Local conversation records for the **2026-11-19** integration session and
  **2026-11-26–28** planning, implementation, audit, and migration session.
- The two session checkpoints, including the candidate-snapshot planning and
  migration checkpoints.
- Session file-touch records, which distinguish files patched in those sessions
  from other dirty worktree paths.
- Current files under `frontend/` and `src/`.
- Git status, current `HEAD`, reachable commit history, and file-specific
  history, including the commits that removed CV upload/parsing components.
- Read-only Alembic and PostgreSQL metadata queries against the configured
  local database. No credentials are reproduced here.
- A read-only duplicate requirement query and current focused test/syntax
  checks.

**Important baseline limitation:** `frontend/` is untracked in the current
worktree, so Git has no ordinary tracked diff for those files. Session file
records confirm when many files were patched, and the 2026-11-19 response
describes the initial application flow, but not every original frontend byte
can be recovered. The report therefore identifies known changes and marks
uncertain before/after details instead of presenting a fabricated diff.

### 1.3 Repository baseline

The current branch is `phase-1-merged-endpoints-backend`; `HEAD` at the time of
this report is `bfb90c0` (“All endpoints are checked repetitive endpoints are
removed”), dated 2026-11-26. Its preceding history includes:

- `e519780` (2026-11-17): candidate and CV file management.
- `2d71440` (2026-11-17): job and requirements endpoints/business logic.
- `21d5541` (2026-11-18): backend endpoint merge.
- `2c21c78` (2026-11-20): removal/refactoring of service and storage files.
- `c1cbfc1` (2026-11-22): auth/helper refactor and removal of CV file route
  components.
- `32c8612` and `2a72780` (2026-11-24): authentication/authorization and HR
  controller/repository refinements.
- `bfb90c0` (2026-11-26): endpoint cleanup.

The backend already had jobs, candidates, CV records, applications, a
`JobRequirement` model, HR authentication/RBAC, and HR routes before the later
front-end and snapshot work. The exact starting uncommitted tree from the
first front-end task is unavailable. At the current `HEAD`, the front-end
directory is not tracked, and the `Application` model in `HEAD` does not yet
contain the current snapshot/ATS fields.

---

## 2. Chronological phases

### Phase 0 — Existing backend foundation (before the front-end integration)

**Starting behavior evidenced by Git history and current predecessor files**

- Jobs, candidates, CV files, applications, and job requirements already had
  SQLAlchemy models and repositories.
- `aa7da30d5100` had already changed `job_requirements` from separate
  `type`/`content`/`required` columns to a JSONB `schema_definition` plus
  `last_edited`.
- `c3f1a9e7b2d4` had already added HR roles/account status, approval metadata,
  admin-per-company enforcement, the job-title catalog, and `jobs.job_title_id`.
- The HR portal backend had separate Admin and Member router groups.
- The initial Git history contains no tracked `frontend/` tree at current
  `HEAD`; a complete frontend starting snapshot cannot be established from Git.

**Status:** Existing platform foundation, not created by the later application
snapshot implementation.

### Phase 1 — Setup, route inventory, and initial frontend shell (2026-11-19)

The user first asked how to run the project and its endpoints, then requested
an endpoint-use scan, a comparison of the CV-matching notebook with the
application, and an explanation of the project architecture. These were
inspection/explanation turns; no individual code changes are established for
those questions.

The session file history records initial writes to:

- `frontend/index.html`
- `frontend/css/main.css`
- `frontend/js/api.js`
- `frontend/js/auth.js`
- `frontend/js/config.js`
- `frontend/js/app.js`
- `frontend/README.md`

These files form a static, vanilla-JavaScript HR frontend. The initial shell
uses the `#`-based HR navigation, shared fetch wrapper, configurable API origin,
and `sessionStorage` authentication state. The original source prior to these
writes is **not recoverable**; the session log records patch operations but
does not provide a complete Git diff.

**Status:** The files remain in the current worktree. They are untracked by
Git. The current contents are described in [Section 5](#5-frontend-integration-details).

### Phase 2 — Initial CV-parsing public application (2026-11-19)

The user requested an end-to-end public application flow with CV upload,
parsing, form autofill, candidate review, and final application submission.
The historical implementation report described this sequence:

1. `GET /api/jobs/public/{job_id}` loaded a published job.
2. `POST /api/cv-files/upload` staged a PDF and returned a `file_id`.
3. `POST /api/v1/cv/process/{file_id}` parsed the staged CV without creating
   an application.
4. `POST /api/v1/jobs/{job_id}/apply` submitted the reviewed candidate form
   with `cv_file_id` and `candidate_data`.

The earlier reviewed JSON fields were reported as `name`, `email`, `phone`,
`website`, `skills`, `experience`, `education`, `projects`, and
`other_details`. That is **not** the current snapshot contract.

The same session report described the public page as `/apply/{job_id}` and
served by FastAPI. The current page and `main.py` do not establish that route
or static-file mount; see [Section 5.4](#54-public-job-link-and-application-page).
The earlier report said a migration was prepared for job-scoped CV staging and
application `schema_definition`; its exact source is no longer available and
the migration is absent from the current revision graph.

The report at the time said these tests/checks passed: Python AST parsing of 26
files, JavaScript syntax check, and `git diff --check`. It could not verify
live API calls, the migration against PostgreSQL, actual model inference, or
browser behavior. It reported the Playwright browser executable unavailable
and noted there was no expiry/cleanup policy for staged CVs.

**Status:** Superseded as the public application UX and request flow. Some
underlying `CvFile`/`CvParsed` models remain, but the current application page
does not stage and parse a CV before submission.

### Phase 3 — Uvicorn import error during staged upload work (2026-11-19)

The user supplied a Uvicorn `--reload` subprocess traceback. The exact
exception was:

```text
File "...src\routes\cv_file_route.py", line 20, in <module>
    job_id: int = Form(...),
NameError: name 'Form' is not defined
```

The assistant’s response/fix is not present in the accessible turn record, so
no source-level correction can be asserted. The affected route was later
deleted from the repository in commit `c1cbfc1` (2026-11-22), along with its
controller. Thus the original import failure is no longer on the current
route-import path, but the staged upload endpoint itself is no longer active.

**Status:** Error-triggering route removed; no evidence that the route was
repaired and retained.

### Phase 4 — Public application-link request (2026-11-19)

The user requested a published-job application link containing the actual job
ID, giving `/apply/{job_id}` as an example. The current frontend implements a
copy action that uses the actual numeric `job.id` and creates:

```text
<current frontend origin>/apply.html?job_id=<id>
```

The application page reads `job_id` from the query string. The accessible
conversation/file record does not establish exactly which turn first added
`copyApplicationLink`; the current code proves it is present, and session
records show `frontend/js/app.js` was written in the initial frontend phase
and later edited again.

**Status:** A link is present, but the actual URL differs from the requested
example `/apply/{job_id}`. `frontend/README.md` still documents the old
`/apply/{published_job_id}` form.

### Phase 5 — Removal/refactoring of the earlier CV stack (2026-11-20–24)

Reachable Git history records these removals:

- Commit `2c21c78` (2026-11-20) deleted
  `src/services/candidate_service.py`,
  `src/services/cv_file_service.py`, and
  `src/storage/{__init__.py,base.py,local_storage.py}`.
- Commit `c1cbfc1` (2026-11-22) deleted
  `src/controllers/cv_file_controller.py` and
  `src/routes/cv_file_route.py`.
- Commit `32c8612` (2026-11-24) deleted
  `src/repositories/cv_file_repository.py`,
  `src/repositories/cv_parsed_repository.py`,
  `src/routes/cv_router.py`,
  `src/schema/cv_file_schema.py`, and
  `src/schema/cv_parsed_schema.py`.

The exact disposition of the one-off 2026-11-19
`cv_parsing.py`/`cv_parsing_service.py` patches, the staged-flow migration
draft, and the temporary test PDF is not recorded as a tracked deletion.
They are absent from the current tree. The staged-flow migration is also not
an ancestor of the current database revision.

**Status:** Staged upload/parse services and routes were removed in successive
refactors. Current candidate application still validates and stores the
submitted PDF directly.

### Phase 6 — Job requirement editor changes (2026-11-19)

The user requested frontend/backend comparison and then job requirement form
support. Session records show writes to:

- `frontend/js/posting-form.js`
- `src/controllers/hr_member_controller.py`
- `src/repositories/posting_repository.py`
- `src/schema/posting_schema.py`

This introduced or expanded the HR posting form’s dynamic requirement
collection and the backend posting response/create/update integration. The
exact first-turn diff is not available; the current form/schema implementation
is documented in [Section 7](#7-job-requirements-and-responsibilities).

**Status:** The form and active HR posting route remain. Some current update
behavior is faulty; see [Section 12](#12-bug-and-mismatch-history).

### Phase 7 — Member approval question and investigation-only audit

On 2026-11-24, the user asked what `approve_member` did. The assistant
explained that the then-current function looked up a company-scoped member,
activated it, set `approved_by_id` and `approved_at`, committed, and returned
`MemberOut`.

On 2026-11-26, the user separately requested an investigation-only full
Approve/Reject trace. No files were modified for that investigation. Its
then-current findings were:

- The UI expected a member identifier and could form
  `/members/undefined/approve` when the response did not contain `id`.
- Reject had no matching backend endpoint.
- The backend’s action names/routes did not match the presumed
`approve`/`reject` names.

The current working tree differs from the investigated snapshot: current
`MemberOut` has `id`, `status`, and `created_at`; the actual action is
`active_member`/`active`; and the current UI displays **Activate**, not
Approve. The changes to `src/schema/hr_member_schema.py` that add those
fields are dirty relative to `HEAD` but are not in the file-touch list for
the implementation sessions covered here. Their author/time is therefore
**not established**. The current tree still has no Decline UI or decline
route.

**Status:** Investigation only; no code changes made for the audit.

### Phase 8 — Approved Phase 1 job requirements and manual application work
(2026-11-26)

The user required, among other items:

- No selecting the first `JobRequirement` if duplicates exist; conflict and
  avoid mutation instead.
- `jobs.location` and `jobs.experience_level` remain authoritative; JSONB
  stores required/preferred flags.
- New jobs get exactly one requirement row in the same transaction, including
  an empty/default schema; old jobs without a row remain readable; reads do not
  create rows; an explicit requirement edit may create a missing row; basic
  edits must not erase requirement data.
- Candidate snapshots must come from the current application request, never a
  later Candidate profile; existing historical snapshots remain null.
- Preserve authentication, ownership, pipeline behavior, actual routes, and
  frontend contracts; do not run production migrations or resolve data
  conflicts destructively.

The approved implementation added the active HR posting requirement schema,
service, persistence, API projection, form fields, and public job detail
response. It also changed candidate application to manual form submission and
added PDF extension/size/content checks. Five scalar application snapshot
columns were added in revision `9e1f4c8b2a71`.

The first read-only duplicate inspection reported zero duplicate groups in
the configured database. The unique constraint migration draft was not
retained or applied. A current read-only query also returned zero duplicate
groups.

The session file history records the implementation touching the files
enumerated in [Sections 3 and 4](#3-frontend-file-inventory). Focused tests
were reported as 10 passing at that stage; a later checkpoint reported
JavaScript syntax and Python AST checks passing. Full test discovery was not
clean because of unrelated missing test modules/dependencies.

**Status:** Job requirement and manual PDF application paths remain, subject
to the current issues listed later.

### Phase 9 — Candidate snapshot JSONB, exact contract, and migration
(2026-11-28)

The approved candidate-snapshot change first required preserving form-submitted
JSON exactly, storing GitHub/LinkedIn values together in a `portfolio` string
list, not validating those links as URLs, constructing each snapshot from the
current request, and displaying stored application data in HR details.

The user then clarified:

- Database `candidate_snapshot` stays nullable for historical rows, but new
  applications require a valid snapshot.
- New snapshots always include `portfolio`; no links means `[]`.
- Education fields are exactly `degree`, `University`,
  `field_of_study`, `graduation_year`; all are strings.
- Language fields are exactly `language`, `proficiency`.
- Do not alias old `institution`/`year` fields.
- Keep the legacy `candidate` API property.
- Keep legacy scalar columns; no removal/backfill in this migration.

The first education shape was reported as `degree`/`institution`/`year`.
That was corrected. The current schema uses the exact capitalized
`University` key and rejects old keys.

Revision `74c1d9a83b20` was reviewed and approved, then applied to the
configured local database. It only adds nullable JSONB
`applications.candidate_snapshot`; it has no data backfill or legacy-column
removal. Its downgrade refuses to drop the column if non-null snapshots exist.

**Status:** Current snapshot implementation and migration are present and
verified; detailed contracts appear in Sections 8–11.

### Phase 10 — Current documentation preparation

The current report preparation performed read-only Git/source/history
inspection, read-only PostgreSQL queries, focused unit tests, and JavaScript
syntax checks. The only intended persistent change is this requested Markdown
document. No application source, migration, database row, or Git commit is
being changed.

---

## 3. Frontend file inventory

All current files below are under an untracked `frontend/` directory. Session
records say many were written during the initial integration and later
patched, but Git cannot provide a conventional baseline diff for them.

| File | Historical/current responsibility and change record | Current state |
|---|---|---|
| [`frontend/index.html`](../frontend/index.html) | Initial HR shell written in the 2026-11-19 frontend phase. Loads `css/main.css` and module `js/app.js`; contains `#app` and toast region. No later touch is recorded. | Present; HR SPA entry point. |
| [`frontend/js/config.js`](../frontend/js/config.js) | Initial shared API origin and page-size config. `API_BASE_URL` reads `window.FLOWWISE_API_URL`, defaults to `http://localhost:8000`, and strips trailing slashes; `PAGE_SIZE=20`. | Present. |
| [`frontend/js/api.js`](../frontend/js/api.js) | Initial shared `request()` wrapper and `ApiError`. Adds JSON `Accept`, optional Bearer token, JSON/form-url-encoded/FormData bodies, fetch error conversion, status parsing, 204 handling, and 401 session clearing/event. FormData does not set `Content-Type`, allowing the browser boundary. | Present; used by HR and candidate UI. |
| [`frontend/js/auth.js`](../frontend/js/auth.js) | Initial HR token lifecycle helper. Stores access token/expiry in `sessionStorage`, checks expiry, clears token, and dispatches `flowwise:session-expired`. | Present. |
| [`frontend/js/app.js`](../frontend/js/app.js) | Initial HR SPA, later patched for posting requirements, application links, snapshot display and ATS value rendering. Current functions include `renderTeam()` (around line 520), `renderJobs()` (459), `openApplicantDetails()` (737), `openMemberStatusAction()` (807), `submitForm()` (819), `handleClick()` (972), and `runMemberAction()` (1124). It also owns dashboard, company, job-title, applicant, login/register, and posting interactions. | Present; current integration consumer. |
| [`frontend/js/posting-form.js`](../frontend/js/posting-form.js) | Added/modified in the requirement-form work. Renders posting details, responsibilities, requirements, required/preferred location and experience-level selectors, education entries, skill chips, matching weight; `buildPostingPayload()` maps the form to job fields plus `schema_definition`. | Present. It currently does not offer a preferred flag per field-of-study; see Section 7. |
| [`frontend/apply.html`](../frontend/apply.html) | Added for public application; later changed from staged upload/parse/review to one manually entered application form. Current page hosts the job card, PDF input, application form, notices, success card, stylesheet and `apply.js`. | Present; static page. |
| [`frontend/js/apply.js`](../frontend/js/apply.js) | Initially implemented staged CV upload, parsing, review, and final submission (per the 2026-11-19 report). Replaced in later integration with `candidateDataFromForm()`, query-string `job_id`, public job GET, dynamic education/skills/languages, FormData `candidate_data` JSON plus `cv_file`, and success/error states. Education was corrected to exact `University` and `graduation_year` names in the final correction. | Present; old parser flow no longer used. |
| [`frontend/css/main.css`](../frontend/css/main.css) | Initial HR SPA styling; no later integration touch is recorded. | Present. |
| [`frontend/css/apply.css`](../frontend/css/apply.css) | Created with application page; later updated for education-entry layout. | Present. |
| [`frontend/README.md`](../frontend/README.md) | Created during the first frontend work. Describes how to run frontend/backend and lists endpoints. Its candidate-workflow description is now stale: it says backend-served `/apply/{id}`, separate `/api/cv-files/upload`, and `/api/v1/cv/process/{file_id}`, while the current `main.py` does not register those CV routes and `apply.js` submits one multipart request from `apply.html?job_id=...`. | Present, not corrected in this task. |
| `frontend/test-cv.pdf` | A temporary CV test file is listed in the 2026-11-19 session write records. | Absent now. Exact deletion/cleanup event is not recoverable. |

### Frontend functions and exact current data flow

1. HR copies a link through `copyApplicationLink(jobId)` in `app.js`; it
   validates a numeric ID and creates `apply.html?job_id=<id>` on the current
   origin.
2. `apply.js` reads `job_id` from `URLSearchParams`, then calls the public job
   detail route and renders title, company, location, employment type,
   experience level, description, responsibilities, and requirements.
3. Repeatable education inputs use `degree`, `University`, `field_of_study`,
   `graduation_year`; skill inputs become a string array; language entries use
   `language`/`proficiency`.
4. `candidateDataFromForm()` returns the contract in Section 8.3. It builds
   `portfolio` from GitHub and LinkedIn text inputs, filters only empty strings,
   and does no URL/platform validation or trimming. No links produces `[]`.
5. Submission appends JSON-stringified candidate data and the file to `FormData`
   and sends `POST /api/v1/jobs/{job_id}/apply` with `auth:false`.
6. The shared API helper adds `Accept: application/json`, omits Authorization
   when requested, and leaves multipart `Content-Type` to the browser. A
   success locks form controls and shows the success panel; an error is shown
   in the form notice and allows retry.

### Files inspected but not known to be modified

`frontend/js/api.js`, `auth.js`, `config.js`, `frontend/index.html`, and
`css/main.css` are part of the current integration surface. The session file
record places their initial writes in the early frontend phase but shows no
later edits to them. It does not establish their pre-task contents.

---

## 4. Backend file inventory

### 4.1 Active files patched in the approved Phase 1/snapshot sessions

| File | Change and current responsibility |
|---|---|
| [`src/.env.example`](../src/.env.example) | Added `MAX_CV_UPLOAD_SIZE_BYTES=10485760` for a 10 MiB server limit. `CHUNK_SIZE` already exists as a setting; current default is 512000 bytes in `helpers/config.py`. |
| [`src/helpers/config.py`](../src/helpers/config.py) | Added/used the CV upload maximum and chunk-size settings. Settings load `src/.env`; current values include a 10 MiB max and 512000-byte chunks. |
| [`src/models/db/flow_wise/schema/application.py`](../src/models/db/flow_wise/schema/application.py) | First added scalar submitted-snapshot fields; later added nullable PostgreSQL JSONB `candidate_snapshot`. Retained legacy scalar fields. Existing nullable `ats_score` Float and `score_breakdown` JSON are present and were preserved; prior history says those ATS fields pre-existed the snapshot work. |
| [`src/models/db/flow_wise/schema/job_requirements.py`](../src/models/db/flow_wise/schema/job_requirements.py) | Current `JobRequirement` holds `job_id`, `last_edited`, non-null JSONB `schema_definition`, non-null float `weight`, and a many-to-one relationship to Job. No unique constraint exists on `job_id`. |
| [`src/schema/posting_schema.py`](../src/schema/posting_schema.py) | Added the active posting JSONB validation shape, required/preferred tuples, default requirement sections, and create/update/output schemas. |
| [`src/schema/job_schema.py`](../src/schema/job_schema.py) | Public/legacy job response includes `schema_definition`, `weight`, and optional `company_name` in addition to Job fields. |
| [`src/schema/applicant_review_schema.py`](../src/schema/applicant_review_schema.py) | Added typed snapshot, status, submitted legacy values, ATS score, CV parsing fields, and applicant detail response contract; retains `candidate`. |
| [`src/schema/candidate_schema.py`](../src/schema/candidate_schema.py) | Added strict `EducationSnapshot`, `LanguageSnapshot`, and `CandidateSnapshot`; separate legacy Candidate CRUD schemas remain in the same file. |
| [`src/services/job_requirement_service.py`](../src/services/job_requirement_service.py) | New service to create, read, and update requirement state while locking the parent Job and returning conflicts when duplicate rows are found. |
| [`src/repositories/posting_repository.py`](../src/repositories/posting_repository.py) | Company-scoped posting repository. Loads requirement relationship and applicant counts for HR posting outputs. |
| [`src/repositories/job_repository.py`](../src/repositories/job_repository.py) | Connects legacy/public Job reads/writes to JobRequirement service; public listing/detail filter to published jobs and attach public company name. Conflicts are checked rather than selecting the first requirement row. |
| [`src/controllers/hr_member_controller.py`](../src/controllers/hr_member_controller.py) | Active HR posting creation/edit/open/close, applicant pipeline, snapshot response mapping, and posting output composition. Contains a current requirement-update detection bug documented in Section 12. |
| [`src/controllers/job_controller.py`](../src/controllers/job_controller.py) | Public/legacy job service methods; added/used public single-job lookup and response conversion. |
| [`src/routes/job_router.py`](../src/routes/job_router.py) | Public legacy job list and detail: `GET /api/jobs/public` and `GET /api/jobs/public/{job_id}`. |
| [`src/routes/apply_router.py`](../src/routes/apply_router.py) | Current public multipart application route, submitted snapshot validation, CV checks, Candidate reuse, CV/application persistence. It replaced the earlier staged `cv_file_id` submission. |
| [`src/tests/test_application_snapshots.py`](../src/tests/test_application_snapshots.py) | Checks nullable JSONB model type, five legacy columns, and nullable ATS score. |
| [`src/tests/test_pdf_validation.py`](../src/tests/test_pdf_validation.py) | Tests readable one-page PDF and rejects empty/text data passed to PyMuPDF. |
| [`src/tests/test_posting_requirements_schema.py`](../src/tests/test_posting_requirements_schema.py) | Tests requirement JSON validation and normalization, including case-insensitive duplicate merging. |
| [`src/tests/test_apply_candidate_snapshot.py`](../src/tests/test_apply_candidate_snapshot.py) | Fake-session route tests for request-only snapshot, no update to reused Candidate, empty portfolio, required portfolio, and old education-key rejection. |
| [`src/tests/test_candidate_snapshot_schema.py`](../src/tests/test_candidate_snapshot_schema.py) | Tests strict schema, duplicate submitted candidate entries, no URL validation, exact education keys, and zero ATS score serialization. |

### 4.2 Historical files changed for the initial CV-parser attempt

These files were recorded as created/modified on 2026-11-19. Their exact
patches are not all available. Current status and removal evidence are shown.

| Historical path | Recorded role/change | Current status |
|---|---|---|
| `README.md` | Updated to document the early application integration and run/API details. | Present and tracked; current contents include a repository-status note and some stale API descriptions. |
| `src/controllers/candidate_controller.py` | Patched in initial workflow to support candidate-side service operations. | Present; the new route does not use it to create application snapshots. |
| `src/controllers/cv_file_controller.py` | Added/modified for staged CV actions. | Deleted in commit `c1cbfc1`. |
| `src/controllers/job_controller.py` | Patched for public job response and lookup. | Present; later patched again. |
| `src/main.py` | Patched to register/integrate routes during early workflow. | Present; current working tree is dirty relative to `HEAD`. It currently registers HR auth/admin/member, apply, candidate CRUD, and job routers; it does not mount static frontend files or register CV parsing/upload routers. |
| `src/models/db/flow_wise/schema/application.py` | Modified for the earlier reviewed application payload; later changed again for scalar and JSONB snapshots. | Present; current model is authoritative. |
| `src/models/db/flow_wise/schema/candidate.py` | Recorded as touched; the earlier report said the diff was only a blank-line change. | Present; no functional field change is attributed to that earlier patch. |
| `src/models/db/flow_wise/schema/cv_file.py` | Modified for CV file/hash/staging usage. | Present; current model retains candidate ID, path, optional hash, timestamps and relationships, but no current application `cv_file_id` staging step. |
| `src/repositories/cv_file_repository.py` | Staged-CV repository. | Deleted in commit `32c8612`. |
| `src/repositories/cv_parsed_repository.py` | Parsed-CV data repository. | Deleted in commit `32c8612`. |
| `src/repositories/job_repository.py` | Patched for public jobs, requirements and application flow. | Present; modified again in Phase 1. |
| `src/routes/apply_router.py` | First staged-CV application endpoint, later replaced with direct upload/snapshot handling. | Present; current code is active. |
| `src/routes/candidate_route.py` | Candidate CRUD route integration. | Present; it is separate from application submission. |
| `src/routes/cv_file_route.py` | Staged upload route; produced the historical missing-`Form` import error. | Deleted in commit `c1cbfc1`. |
| `src/routes/cv_parsing.py` | Recorded as a new parser route patch. | Absent; no tracked deletion event or exact contents are available. |
| `src/routes/cv_router.py` | Earlier parse workflow route. | Deleted in commit `32c8612`. |
| `src/routes/job_router.py` | Patched for public job route(s). | Present; later patched. |
| `src/schema/applicant_review_schema.py` | Patched for earlier parsed/reviewed candidate response. | Present; later updated to the snapshot contract. |
| `src/schema/application_schema.py` | Patched for application response fields. | Present; current basic `ApplicationResponse` does not include candidate snapshot or ATS fields. |
| `src/schema/cv_file_schema.py` | Staged CV schemas. | Deleted in commit `32c8612`. |
| `src/schema/cv_parsed_schema.py` | Parsed CV schemas. | Deleted in commit `32c8612`. |
| `src/schema/job_schema.py` | Job schema changes for public details/payload. | Present; later updated. |
| `src/services/candidate_service.py` | Candidate service layer used by earlier CRUD flow. | Deleted in commit `2c21c78`; a different current `candidate_services.py` exists. |
| `src/services/cv_file_service.py` | Staged CV service. | Deleted in commit `2c21c78`. |
| `src/services/cv_parsing_service.py` | Recorded parser service addition. | Absent; exact removal history is not recoverable. |
| `src/storage/local_storage.py` | Local storage implementation for the earlier upload flow. | Deleted in commit `2c21c78`. |
| `src/requirements.txt` | Earlier report said parser dependencies `torch`, `transformers`, and `accelerate` were added for model inference. | Current file does not list those packages. They are not needed by the current manual PDF-check path. |
| `src/models/db/flow_wise/alembic/versions/d4c7f5a1b9e2_public_cv_application_payload.py` | Earlier assistant report said this draft supported job-scoped staging and persisted reviewed data to `applications.schema_definition`. | Absent from current migration directory and not in current DB revision chain; exact operations/downgrade and deletion event are not recoverable. |
| `frontend/test-cv.pdf` | Temporary test input recorded in session file history. | Absent from worktree. |

### 4.3 Relevant files inspected but not changed by the later implementation

The following active backend files were inspected to follow contracts and
ownership, but are not in the session file-touch list for the Phase 1/snapshot
patches:

- [`src/models/db/flow_wise/schema/candidate.py`](../src/models/db/flow_wise/schema/candidate.py):
  profile columns are `full_name`, `email`, `phone`, `education`, `portfolio`,
  `status`, and `created_at`.
- [`src/models/db/flow_wise/schema/job.py`](../src/models/db/flow_wise/schema/job.py):
  location/experience level live on Job; requirements are a relationship.
- [`src/repositories/applicant_repository.py`](../src/repositories/applicant_repository.py):
  company-scoped application detail query, eager-loads Job/CV/Candidate/parsed
  CV.
- [`src/routes/hr_admin_router.py`](../src/routes/hr_admin_router.py),
  [`src/routes/hr_member_router.py`](../src/routes/hr_member_router.py), and
  [`src/routes/hr_auth_router.py`](../src/routes/hr_auth_router.py):
  existing authentication, company, member, posting, and applicant routes.
- [`src/schema/hr_member_schema.py`](../src/schema/hr_member_schema.py) and
  [`src/controllers/hr_admin_controller.py`](../src/controllers/hr_admin_controller.py):
  current member API/action contract. These paths are dirty relative to
  `HEAD`; the current `MemberOut` addition is not attributed to this report’s
  implementation sessions.
- [`src/models/db/flow_wise/schema/cv_file.py`](../src/models/db/flow_wise/schema/cv_file.py)
  and `cv_parsed.py`: persistent CV/parsed CV models remain even though their
  staged parser routes/services were removed.

---

## 5. Frontend integration details

### 5.1 API base URL, headers, session, and errors

`frontend/js/config.js` defines:

```js
window.FLOWWISE_API_URL || "http://localhost:8000"
```

`frontend/js/api.js` is the shared client:

- Uses `fetch()` against `${API_BASE_URL}${path}`.
- Always sends `Accept: application/json`.
- Adds `Authorization: Bearer <token>` unless `auth:false`.
- JSON bodies are stringified and receive `Content-Type: application/json`.
- Login uses `application/x-www-form-urlencoded`.
- FormData is sent as-is; it does not set the boundary header manually.
- Fetch/network failures become `ApiError(status=0, ...)`.
- Non-2xx bodies are parsed as JSON if possible; `detail`/`message` becomes
  the displayed error.
- A 401 clears `sessionStorage` auth and dispatches
  `flowwise:session-expired`.
- A 204 returns `null`.

`frontend/js/auth.js` stores the token and expiry in `sessionStorage`, schedules
expiry cleanup, and emits the same session-expired event. `app.js` calls the
public registration/login endpoints without auth, then calls `/me` with the
stored bearer token. No cookie credentials are configured by the frontend.

### 5.2 CORS and static serving

Current [`src/main.py`](../src/main.py) configures CORS for exactly
`http://127.0.0.1:5500` and `http://localhost:5500`, allows all methods/headers,
then registers the API routers. It does not mount `frontend/` as static files.
The public page therefore needs a separate static server (the frontend README
shows Python’s HTTP server) unless another server is configured externally.

`frontend/apply.html` also sets the API origin to
`http://localhost:8000` by default. `frontend/index.html` relies on the shared
config fallback. A frontend served from a different origin/port is not on the
current explicit CORS allowlist.

### 5.3 HR authentication and management UI

`frontend/js/app.js` implements:

- Login with email passed as OAuth2 `username` and password.
- Company/admin registration with nested `{company, admin}` JSON.
- `/me` session validation and role-dependent navigation.
- Company profile PATCH.
- Password change and replacement token.
- Job-title CRUD.
- Posting CRUD and open/close actions.
- Member add/edit/status actions.
- Applicant list/details/status pipeline.
- Dashboard data derived from existing posting/applicant APIs, not a separate
  analytics endpoint.

The client uses cached paginated responses and explicitly validates the
`{items,total,limit,offset}` shape. It catches API errors and shows them in
toasts/page errors. Dashboard applicant retrieval uses up to four concurrent
posting requests.

#### Current member action mismatch

The current frontend renders an **Activate** action using
`data-action="active-member"` and `data-id="${member.id}"`. The confirmation
dialog carries that `data-id`, and `handleClick()` passes it to
`runMemberAction(operation, memberId)`. That function maps to
`POST /api/v1/hr/admin/members/{id}/active`.

There is no current **Approve** or **Reject** button. `active_member` performs
approval semantics in the backend; the frontend label/action name is
“Activate”/`active-member`. There is no `/decline` endpoint or UI action.
Current `MemberOut` in the dirty working tree carries `id`, so the prior
undefined path is not expected from that response shape if that version is
running. The source-attribution/timing for the uncommitted schema change is
unknown.

### 5.4 Public job link and application page

The current `copyApplicationLink(jobId)` validates that the ID is numeric and
returns:

```text
${window.location.origin}/apply.html?job_id=${id}
```

It uses `navigator.clipboard.writeText()` and a textarea fallback. Published
postings expose a “Copy application link” button. This links by database job
ID, not title or array index.

The URL is **not** `/apply/{job_id}` and `src/main.py` does not serve the page.
The public page reads query `job_id`, calls the public job API, and hides
application controls when the job ID is missing or the GET fails.

### 5.5 Candidate application form

The current `frontend/apply.html` has a PDF chooser and an application section.
The form is generated by `renderApplicationForm()` in `apply.js`. Dynamic
controls support zero or more education, skill, and language rows. Native
`reportValidity()` runs before submission; the browser’s email/required
constraints are used. The file is required, checked for `.pdf` filename
extension and a hard-coded 10 MiB client cap. The server independently checks
the PDF content and configured size.

The candidate submission is one request:

```js
const form = new FormData();
form.append("candidate_data", JSON.stringify(candidateDataFromForm()));
form.append("cv_file", file);
await api.post(`/api/v1/jobs/${jobId}/apply`, null, { form, auth: false });
```

There is no standalone upload call, parse call, or staged `cv_file_id` in this
current code. The success state disables fields and shows a confirmation
panel. A failed request re-enables the submit button and displays the returned
error message.

---

## 6. Backend routes and contracts

### 6.1 Current relevant routes

| Route | Authorization | Purpose |
|---|---|---|
| `GET /api/jobs/public` | Public | Published job listing, legacy `JobResponse`. |
| `GET /api/jobs/public/{job_id}` | Public | Published job detail with optional public company name and requirements projection. |
| `POST /api/v1/jobs/{job_id}/apply` | Public | Validate multipart snapshot and CV, reuse/create Candidate, persist CV/Application. |
| `POST /api/v1/hr/auth/register-admin` | Public | Register company + Admin. |
| `POST /api/v1/hr/auth/login` | Public | OAuth2 password form login. |
| `GET /api/v1/hr/auth/me` | HR bearer token | Return current HR account. |
| `POST /api/v1/hr/auth/change-password` | HR bearer token | Change password, rotate token. |
| `GET/PATCH /api/v1/hr/admin/company` | Admin | Company profile. |
| `POST/GET /api/v1/hr/admin/members` | Admin | Create/list company members. |
| `GET/PATCH /api/v1/hr/admin/members/{member_id}` | Admin | Read/update member. |
| `POST /api/v1/hr/admin/members/{member_id}/active` | Admin | Active/approval action. |
| `POST /api/v1/hr/admin/members/{member_id}/disable` | Admin | Disable active member. |
| `DELETE /api/v1/hr/admin/members/{member_id}` | Admin | Current implementation calls `disable_member`; does not hard-delete. |
| `POST/GET/PATCH /api/v1/hr/job-titles...` | Member or Admin (`require_member`) | Job-title catalog. |
| `POST/GET/PATCH /api/v1/hr/postings...` | Member or Admin (`require_member`) | Posting create/read/update. |
| `POST /api/v1/hr/postings/{job_id}/open` | Member or Admin | Publish. |
| `POST /api/v1/hr/postings/{job_id}/close` | Member or Admin | Close. |
| `GET /api/v1/hr/postings/{job_id}/applicants` | Member or Admin | Company-scoped applicant listing. |
| `GET /api/v1/hr/applicants/{application_id}` | Member or Admin | Company-scoped applicant details. |
| `PATCH /api/v1/hr/applicants/{application_id}/status` | Member or Admin in current router | Advance applicant pipeline. |
| `/api/v1/hr/admin/postings...` and `/admin/applicants...` | Admin | Read-only oversight routes. |

The previously described `/api/cv-files/upload` and
`/api/v1/cv/process/{file_id}` endpoints are not registered by current
`src/main.py`/`src/routes/__init__.py`. The current `Candidate` CRUD routes
under `/api/candidates` are separate from public application submission.

### 6.2 Candidate application route behavior

`apply_for_job()` in
[`src/routes/apply_router.py`](../src/routes/apply_router.py#L26):

1. Requires `candidate_data` form text and a `cv_file`.
2. Uses `CandidateSnapshot.model_validate_json()` before database access;
   validation errors become HTTP 422.
3. Requires an existing published Job; missing/unpublished both return 404.
4. Finds Candidate by submitted email; creates identity-only profile
   (`full_name`, `email`, `phone`) if absent. It does not update an existing
   Candidate profile.
5. Rejects another application for the same candidate/job with 409.
6. Validates `.pdf` suffix, reads in configured chunks, enforces byte limit,
   SHA-256 hashes the bytes, rejects empty/encrypted/page-less/unreadable PDFs.
7. Reuses an existing candidate CV with the same hash or stores a new file
   under relative `uploads/cvs/`.
8. Creates Application with `RECEIVED` status and
   `candidate_snapshot=candidate_snapshot.model_dump(mode="json")`.
9. Commits once the file and application are prepared; on commit error it
   rolls back and removes a newly stored file.
10. Returns HTTP 201 and `{message, application_id, candidate_id, cv_file_id}`.

Expected relevant errors: 422 invalid snapshot/empty file/encrypted or
page-less PDF; 404 missing or unpublished Job; 409 already applied; 413 over
size limit; 415 non-PDF extension/unreadable file; 500 file storage failure.

### 6.3 Applicant detail and compatibility

`HRReviewReader.get_applicant()` loads the application under a company-scoped
repository query, then validates `app.candidate_snapshot` if non-null. It
returns:

- The existing `candidate` brief for compatibility.
- `candidate_snapshot` and `snapshot_status`.
- `ats_score`.
- Legacy `submitted_*` scalar fields.
- CV parsing metadata/data and allowed pipeline transitions.

The UI detail modal uses `candidate_snapshot` for submitted profile details.
When absent, it states historical candidate details are unavailable and does
not substitute the current Candidate profile. The API still includes the
current Candidate brief and the legacy response fields as requested.

---

## 7. Job requirements and responsibilities

### 7.1 Existing schema and relationship

The `JobRequirement` table/model predates the Phase 1 form work. Its model is
in [`job_requirements.py`](../src/models/db/flow_wise/schema/job_requirements.py).
It has:

- `id` integer primary key.
- `job_id` non-null FK to `jobs.id`, indexed, `ON DELETE CASCADE`.
- `last_edited` non-null timestamp.
- `schema_definition` non-null JSONB.
- `weight` non-null Float, default `1.0`.
- `job` relationship back-populated by `Job.requirements`.

`Job.requirements` is a collection; the database does not enforce one
requirement row per job. That distinction matters: JSONB `schema_definition`
is not a column on `jobs`; it is on a separate row. Location and experience
level are `jobs.location` and `jobs.experience_level`, not duplicated values
inside the requirements JSON.

### 7.2 Current JSON schema

The active request schema is `JobRequirementSchema` in
[`posting_schema.py`](../src/schema/posting_schema.py#L55). Its JSON shape is:

```json
{
  "responsibilities": "Design and maintain data services.",
  "requirements": "Experience with production data pipelines.",
  "location_required": true,
  "experience_level_required": false,
  "education": [
    {
      "degree": ["Bachelor's", true],
      "field_of_study": [["Data Science", true], ["Statistics", false]]
    }
  ],
  "skills": [["Python", true], ["Spark", false]]
}
```

- `responsibilities`, `requirements`: strings, default `""`.
- `location_required`, `experience_level_required`: booleans, default false.
- `education`: a list; each degree is `[name, required_boolean]`;
  field-of-study entries are `[name, required_boolean]`.
- `skills`: list of `[name, required_boolean]`.
- Matching `weight`: separate positive Float on the JobRequirement row and
  represented in posting request/response.
- Location/experience values themselves remain on `Job`.
- The current schema does **not** define `experience_years`. The HR detail
  renderer has optional handling for a years object, but the current posting
  form/schema does not create or validate it.

The schema trims requirement prose and names, deduplicates skill names
case-insensitively (required wins), and deduplicates field-of-study names.
This behavior applies to job requirement data, not candidate snapshots.
Candidate skill/language duplicates are explicitly preserved.

### 7.3 Create/read/update policy and duplicate handling

`JobRequirementService`:

- `create_initial()` locks the parent Job and inspects all matching rows. More
  than one produces HTTP 409; one existing row also conflicts. If none exists,
  it creates one row using supplied schema or default empty schema and weight.
- `get_state()` returns default schema/weight when no rows exist; with multiple
  rows it reports HTTP 409 instead of choosing one.
- `update_state()` locks/checks rows, reports conflicts on duplicates, returns
  without writes when no record exists and no requirement/weight was sent, and
  creates a missing row for an explicit requirement edit.

The active HR create path creates Job and requirement in the same SQLAlchemy
session and commits after both are prepared. Existing Jobs with no row remain
readable. The read paths project a default schema without persisting it.

Current outputs `_posting_out()` and repository methods check for multiple
rows. One discrepancy remains: legacy `JobController.get_active_jobs()` catches
all exceptions around the repository call, so a duplicate-row 409 can be
converted to 500 on the legacy public list route; the single-public-job method
does not wrap that conflict in the same broad catch.

### 7.4 Duplicate inspection and unique constraint

The initial read-only inspection reported zero duplicate `job_id` groups.
Current verification also returned:

```text
duplicate_requirement_groups=0
```

A uniqueness migration draft named
`d3a7b8c2e901_unique_job_requirement_job_id.py` was briefly created in the
2026-11-26 session file log, then not retained. It is absent from the current
versions folder and was not applied. The service conflict behavior remains the
application-level protection. No duplicate records were merged, deleted, or
rewritten.

### 7.5 Current requirement update bug

In `HRMemberController.update_posting()`, the code does:

```python
updates = data.model_dump(exclude_unset=True)
updates.pop("schema_definition", None)
updates.pop("weight", None)
...
schema_supplied = "schema_definition" in updates
weight_supplied = "weight" in updates
```

Both keys have already been removed, so the HR posting PATCH route does not
detect/send requirement schema or weight updates to `JobRequirementService`.
Basic job fields can still be updated. This is a confirmed current-code defect,
not a completed fix. By contrast, the legacy `JobRepository.update_job()`
checks `model_fields_set` before delegating requirement changes.

---

## 8. Candidate application and snapshot history

### 8.1 Before JSONB snapshot

The `Application` model originally associated an application with a CV file
and Job and had status/timestamps. A 2026-11-26 migration later added five
nullable scalar submitted-value columns:

- `full_name_snapshot`
- `email_snapshot`
- `phone_snapshot`
- `education_snapshot`
- `portfolio_snapshot`

These preserved only a limited set of scalar fields and could not represent
the full submitted structured profile. The current UI/API retains them for
compatibility and legacy use, but the JSONB snapshot is authoritative for
new details.

### 8.2 Candidate profile versus application

`Candidate` is still a separate profile table. Its existing schema stores
identity/contact and legacy scalar education/portfolio values. Each CV points
to a Candidate; Application points to a CV and Job, not directly to Candidate.

For a new application:

- Candidate is looked up by the submitted email.
- Existing Candidate is reused without profile-field mutation.
- Missing Candidate is created from only submitted full name, email, and phone.
- The Application stores the validated current request in `candidate_snapshot`.
- No CV-parsed data or subsequent Candidate update is copied into the snapshot.

Existing Applications may have `candidate_snapshot=NULL`. HR shows
`snapshot_status="legacy_missing"` and does not fabricate a historical snapshot
from current Candidate values.

### 8.3 Exact final snapshot JSON contract

Example:

```json
{
  "full_name": "Ada Lovelace",
  "email": "ada@example.com",
  "phone": null,
  "location": "London",
  "summary": "Analytical engineer.",
  "education": [
    {
      "degree": "Bachelor's",
      "University": "Example University",
      "field_of_study": "Mathematics",
      "graduation_year": "2027"
    }
  ],
  "experience_level": "Mid-level",
  "experience_years": 5,
  "skills": ["Python", "Python"],
  "languages": [
    {"language": "English", "proficiency": "Fluent"}
  ],
  "portfolio": [
    "https://github.com/username",
    "https://www.linkedin.com/in/username"
  ]
}
```

Current Pydantic types/requirements in
[`candidate_schema.py`](../src/schema/candidate_schema.py#L19):

| Field | Type | Required? | Validation/serialization |
|---|---|---|---|
| `full_name` | strict string, max 150 | Yes | Rejects blank; does not trim submitted value. |
| `email` | strict string, max 255 | Yes | Validated with EmailStr adapter; returned string is not normalized by validator. |
| `phone` | strict string or null | No; defaults null | Max 20; no phone-format rule in snapshot model. |
| `location` | strict string or null | No; defaults null | No platform-specific behavior. |
| `summary` | strict string or null | No; defaults null | No transformation. |
| `education` | list of nested education objects | No; defaults `[]` | Each entry requires the four exact keys below; unknown keys forbidden. |
| `experience_level` | strict string or null | No; defaults null | Preserved as supplied. |
| `experience_years` | strict integer or null | No; defaults null | No string-to-integer coercion. |
| `skills` | list of strict strings | No; defaults `[]` | Blank entries rejected; duplicates and values retained. |
| `languages` | list of nested language objects | No; defaults `[]` | Unknown nested keys forbidden. |
| `portfolio` | list of strict strings | **Yes** | Blank entries rejected; list may be empty; no URL/GitHub/LinkedIn validation. |

Education entries have exactly:

```json
{
  "degree": "Bachelor's",
  "University": "Example University",
  "field_of_study": "Data Science",
  "graduation_year": "2027"
}
```

All four values are strict strings and nonblank. Capitalization of
`University` is intentional. Old `institution`/`year` keys are not aliases and
are rejected because extra fields are forbidden and required fields are
missing.

Language entries have exactly:

```json
{"language": "English", "proficiency": "Fluent"}
```

Both values are strict nonblank strings.

There is no top-level `linkedin_url` in the snapshot. The frontend’s
`github_link` and `linkedin_link` input controls are converted to `portfolio`
entries. Empty inputs are omitted; supplied values are not URL-validated or
modified. No links produces `"portfolio": []`. Duplicate skills and
languages are retained.

### 8.4 ATS and HR details

`Application.ats_score` is nullable Float/SQLAlchemy and PostgreSQL
double-precision. The pre-existing `score_breakdown` JSON is also nullable.
This integration did not implement scoring or replace the scoring workflow.

`ApplicantDetailOut.ats_score` is `float | None`. `openApplicantDetails()`
uses an explicit null/undefined check:

- `null`/missing → `"ATS Not Performed"`.
- Numeric `0` → `"0"`.

The HR details modal obtains submitted candidate data only from
`item.candidate_snapshot`. It displays full name, email, phone, location,
education, experience, skills, languages, portfolio, and summary from that
snapshot. The old `candidate` property remains in the API and is used by list
views, but the detail modal does not fall back to it for submitted values.

---

## 9. Models, schemas, and JSON contracts

### 9.1 Relevant SQLAlchemy models

| Model/file | Current table and relevant fields |
|---|---|
| `Application` — [`application.py`](../src/models/db/flow_wise/schema/application.py#L21) | `applications`: integer PK; non-null `cv_file_id` FK (`RESTRICT` on delete), `job_id` FK (`CASCADE`), application-status enum; unique `(cv_file_id, job_id)`; nullable `ats_score` Float, `score_breakdown` JSON, `candidate_snapshot` JSONB; five nullable legacy strings; created/updated timestamps. |
| `Candidate` — [`candidate.py`](../src/models/db/flow_wise/schema/candidate.py) | `candidates`: integer PK; required name/email (email unique); nullable phone, education string, portfolio string; status and created timestamp; one-to-many CV relationship. |
| `CvFile` — [`cv_file.py`](../src/models/db/flow_wise/schema/cv_file.py) | `cv_files`: integer PK; candidate FK; file path; nullable SHA-256 hash; timestamp; relationships to Candidate, optional one-to-one parsed CV, and Applications. |
| `CvParsed` — `cv_parsed.py` | `cv_parsed`: CV FK unique, nullable JSON parsed data, parsing status, timestamp. The model remains although the parser router/repositories were removed. |
| `Job` — [`job.py`](../src/models/db/flow_wise/schema/job.py) | `jobs`: title, description, location, employment enum, experience-level enum, status, creator FK, job-title FK, timestamps; relationships to HR user/company, requirement collection, and applications. |
| `JobRequirement` — [`job_requirements.py`](../src/models/db/flow_wise/schema/job_requirements.py) | `job_requirements`: FK Job, JSONB schema, float weight, last-edited timestamp. No unique job FK. |
| `HRUser` — `hr_user.py` | `hr_users`: company, identity, password, role/status enums, approval metadata and token version; role/status/auth fields were established by earlier migration history. |
| `JobTitle` — `job_title.py` | `job_titles`: company-scoped title/department/description/creator/timestamps; case-insensitive per-company unique index. |

No columns were removed by the current snapshot migration. The old five scalar
snapshot columns remain in model and database.

### 9.2 Relevant Pydantic schema files

- [`src/schema/candidate_schema.py`](../src/schema/candidate_schema.py):
  `CandidateSnapshot`, `EducationSnapshot`, `LanguageSnapshot`, plus legacy
  Candidate CRUD schemas. Snapshot models use `extra="forbid"` and strict
  nested types. Candidate CRUD models are distinct and have their own legacy
  field/validation rules.
- [`src/schema/posting_schema.py`](../src/schema/posting_schema.py):
  `EducationRequirement`, `JobRequirementSchema`, `PostingCreateRequest`,
  `PostingUpdateRequest`, `PostingOut`. It holds job requirement flags and
  tuple/list structures.
- [`src/schema/job_schema.py`](../src/schema/job_schema.py):
  legacy `JobCreateRequest`/`JobUpdateRequest`, `JobResponse`,
  `JobWithApplicationsResponse`.
- [`src/schema/applicant_review_schema.py`](../src/schema/applicant_review_schema.py):
  `CandidateBrief`, `ApplicantSummaryOut`, `ApplicantDetailOut`,
  `ApplicationStatusUpdateRequest`.
- [`src/schema/application_schema.py`](../src/schema/application_schema.py):
  basic `ApplicationResponse`; it does not currently include snapshot/ATS.
- [`src/schema/job_requirement_schema.py`](../src/schema/job_requirement_schema.py):
  older generic JobRequirement create/update/response schemas; active HR
  posting routes instead use `posting_schema.py`.
- [`src/schema/hr_member_schema.py`](../src/schema/hr_member_schema.py):
  member create/update/output schemas. Current worktree `MemberOut` includes
  ID/status/time; `HEAD` lacked those fields, and attribution of that dirty
  change is uncertain.

---

## 10. Alembic migration history

### 10.1 Current revision chain

The current single chain is:

```text
0db38c0491ba
  -> bdf653dcab64
  -> aa7da30d5100
  -> c3f1a9e7b2d4
  -> 9e1f4c8b2a71
  -> 2c5e0822a643
  -> 74c1d9a83b20
```

### 10.2 Migration table

| File / revision | Parent | Operations and status |
|---|---|---|
| `0db38c0491ba_initial_schema.py` / `0db38c0491ba` | None | Creates initial candidates, companies, CV files, HR users, parsed CV, jobs, applications, and job-requirements tables, indexes, FKs, and enums. Historical foundation, not added by this integration. Current database is beyond it. |
| `bdf653dcab64_revision.py` / `bdf653dcab64` | `0db38c0491ba` | Alters application timestamps to timezone-aware; removes `applications.candidate_id` and its FK/index; adds unique `(cv_file_id, job_id)`. Existing migration; current database is beyond it. |
| `aa7da30d5100_adding_jsonb_in_the_requirements_type.py` / `aa7da30d5100` | `bdf653dcab64` | Adds non-null `job_requirements.last_edited` and non-null JSONB `schema_definition`; drops legacy `type`, `content`, `required`. Downgrade recreates old columns and drops JSONB/time. Existing migration; current database is beyond it. |
| `c3f1a9e7b2d4_hr_rbac_and_job_titles.py` / `c3f1a9e7b2d4` | `aa7da30d5100` | Adds HR role/status/approval/token-version fields and FKs/index; creates `job_titles` with company/name indexes; adds nullable `jobs.job_title_id` FK/index. Existing migration; current database is beyond it. |
| `9e1f4c8b2a71_application_candidate_snapshots.py` / `9e1f4c8b2a71` | `c3f1a9e7b2d4` | Adds five nullable VARCHAR scalar snapshot columns to `applications`; no backfill. Downgrade drops those columns. Created for Phase 1. It is an ancestor of current DB revision; exact time it was first applied is not recoverable from the current turn log. |
| `2c5e0822a643_add_application_ats_scoring_fields.py` / `2c5e0822a643` | `9e1f4c8b2a71` | Adds nullable Float `ats_score` and nullable JSON `score_breakdown`; downgrade drops them. This file was already present in the dirty workspace before the JSONB change; it is not in the session file-touch list for that change. Current DB revision is beyond it. |
| [`74c1d9a83b20_application_candidate_snapshot_jsonb.py`](../src/models/db/flow_wise/alembic/versions/74c1d9a83b20_application_candidate_snapshot_jsonb.py) / `74c1d9a83b20` | `2c5e0822a643` | Upgrade adds only nullable PostgreSQL JSONB `applications.candidate_snapshot`. No backfill, row update, index, constraint, or legacy-column removal. Downgrade checks for any non-null snapshots and raises `RuntimeError` if present; otherwise drops only the JSONB column. Approved and applied. |

### 10.3 Draft migrations and migration state

- `d4c7f5a1b9e2_public_cv_application_payload.py` was described in the
  2026-11-19 implementation report as a staging/application-payload migration.
  It is absent from the current migration directory and not in the current
  revision chain. Its exact source/upgrade/downgrade cannot be reconstructed.
- `d3a7b8c2e901_unique_job_requirement_job_id.py` was briefly written in the
  Phase 1 session then not retained. It is absent and was not applied; there
  is no unique constraint on `job_requirements.job_id`.
- The prior Phase 1 snapshot migration `9e...` was described as unapplied at
  the time it was prepared. Later preflight found the configured DB at
  `2c5e0822a643`, which is a descendant of `9e...`; therefore it had become
  part of the applied chain by the time `74...` was applied. The exact
  intervening apply event is not recoverable.

Current verification:

```text
alembic current: 74c1d9a83b20 (head)
alembic_version.version_num: 74c1d9a83b20
```

---

## 11. Database state and integrity

The configured database at verification was `localhost:5432/flow_wise`.
Read-only PostgreSQL metadata output:

| `applications` column | PostgreSQL type | Nullable |
|---|---|---|
| `candidate_snapshot` | `jsonb` | YES |
| `full_name_snapshot` | `character varying` | YES |
| `email_snapshot` | `character varying` | YES |
| `phone_snapshot` | `character varying` | YES |
| `education_snapshot` | `character varying` | YES |
| `portfolio_snapshot` | `character varying` | YES |
| `ats_score` | `double precision` | YES |
| `score_breakdown` | `json` | YES |

The migration `74c1d9a83b20` contains no DML and changes only the schema and
Alembic revision marker. No application data was backfilled, inserted,
updated, or deleted by that revision. The downgrade is guarded against dropping
non-null JSONB snapshots.

The current duplicate query grouped `job_requirements` by `job_id` and
returned **zero groups** with more than one row. No cleanup or unique
constraint was performed.

No production database was targeted. Migration preflight and current
verification identify the local configured database. During this report
preparation, database commands were `alembic current` and SELECT-only metadata
and duplicate queries; no migration or DML was run.

---

## 12. Bug and mismatch history

| Issue | Investigation/result | Current status |
|---|---|---|
| Uvicorn reload failed while importing `cv_file_route.py`: `NameError: Form is not defined`. | Exact traceback identifies missing `Form` import at old route line 20. No recorded source correction. The route was later deleted by `c1cbfc1`. | Original exception path removed; staged upload feature not active. |
| Staged CV parsing flow and actual application route evolved. | 2026-11-19 report documented staged upload → parse → reviewed submit with `cv_file_id`. Current frontend/backend instead send `candidate_data` and `cv_file` in one request. | Current manual flow active; old README text is stale. |
| `JobRequirement` duplicates could make first-row selection nondeterministic. | User explicitly prohibited selecting first, merging, deleting, or overwriting. Service/repository output paths check multiple rows and conflict. No uniqueness migration retained. | Application conflict behavior present; public-list controller can incorrectly wrap conflict as 500. |
| Job requirement PATCH silently skips JSON/weight changes. | `update_posting()` removes the two keys before checking whether they were present. | **Unresolved current bug**; basic fields still update. |
| Public job links and page path differ. | Current copy function emits `/apply.html?job_id={id}`; earlier request example and README say `/apply/{id}`. Current page reads query parameter. | Works when static frontend is served at same origin; route/README inconsistency remains. |
| First snapshot education shape did not match approved contract. | Initial `institution`/`year` shape corrected to exact `University`, `field_of_study`, `graduation_year`. Old shape is rejected and tested. | Resolved in current schema/form/HR detail rendering. |
| Historical HR details could accidentally use current Candidate values. | API still returns legacy `candidate` for compatibility, but snapshot status is explicit; detail UI reads only `candidate_snapshot` and shows unavailable legacy details when null. | Current detail UI follows requested snapshot-only behavior. Applicant list still uses `CandidateBrief`. |
| ATS null versus zero rendering. | UI uses null/undefined check rather than truthiness. | Correct by code and test: null is “ATS Not Performed”, zero is “0”. |
| Approve request could use undefined member ID in earlier audit. | At audit time, frontend used `member.id` while the then-inspected response omitted it. Current dirty `MemberOut` includes `id/status/created_at`; the current route uses `/active`, not `/approve`. | Current schema shape resolves that specific missing-field path if deployed; provenance/runtime response not tested. |
| Reject/Decline action mismatch. | Earlier audit found no matching backend reject route. Current `hr_admin_router.py` has `/active` and `/disable`, no `/decline`; current frontend has Activate/Disable/Delete, not Reject. | No Reject/Decline workflow implemented. Do not describe it as implemented. |
| “Delete member” behavior differs from its name/UI. | Current DELETE route calls `disable_member()` then returns 204. That method only permits ACTIVE members; a pending member cannot be deleted this way, and UI claims deletion. | **Confirmed current semantic mismatch.** |
| Member edit displays email field but backend update schema omits email. | Frontend submits `full_name` and `email`; current `MemberUpdateRequest` only defines `full_name` and `password`, so email is not part of the validated update contract. | **Current contract mismatch**; no API test established email editing. |
| Candidate form/UI and API response different generations. | Historical parser report used `name`/`website`/`experience` structures; current strict contract is `full_name`/`portfolio`/`experience_level` etc. | Current frontend and snapshot schema agree on the new contract; README is outdated. |
| Potential SQLAlchemy relationship-assignment error. | No specific historical exception about assigning a `JobRequirement` relationship was found. Current create/update code assigns `job.requirements = [requirement]`; no such runtime error is established. | **Not confirmed; do not treat as a historical bug.** |

---

## 13. Testing and verification

### 13.1 Current checks performed for this report

| Command/check | Result |
|---|---|
| `Set-Location src; ..\.venv\Scripts\python.exe -m unittest tests.test_application_snapshots tests.test_apply_candidate_snapshot tests.test_candidate_snapshot_schema tests.test_posting_requirements_schema tests.test_pdf_validation -v` | **22 tests passed**, 0 failed, 0 skipped. PyMuPDF emitted a deprecation warning for the `fitz` import. |
| `node --check frontend\js\app.js`; `node --check frontend\js\apply.js`; `node --check frontend\js\posting-form.js` | All three completed successfully. |
| `.venv\Scripts\python.exe -m alembic -c src\models\db\flow_wise\alembic.ini current` | `74c1d9a83b20 (head)`. |
| Read-only SELECT from `alembic_version` and `information_schema.columns` | Revision and nullable JSONB/legacy/ATS columns verified; see Section 11. |
| Read-only grouped duplicate query on `job_requirements` | 0 duplicate groups. |
| Attempted `python -m pytest ...` using the project `.venv` | Could not run: `No module named pytest`. No dependency was installed. Equivalent focused `unittest` cases then ran successfully. |

### 13.2 Earlier reported checks

The first 2026-11-19 implementation report recorded Python AST parsing (26
files), JavaScript syntax checking, and `git diff --check` as passing, but said
live API/database migration/model inference and browser validation were not
performed. It recorded Playwright’s browser executable as unavailable.

The 2026-11-26 checkpoint reported 10 focused tests passing, JavaScript
`node --check` for `app.js`, `apply.js`, `posting-form.js`, and `api.js`,
Python AST parsing for 93 files, and FastAPI route import/registration checks.
It also recorded full test discovery failures from unrelated missing modules
or dependencies: `helpers.json_utils`, `controllers.process_controller`, and
`torch`.

Exact historical command strings for those earlier AST/test runs are not
available in the conversation record. Counts/results above are taken from the
reports/checkpoint, not reconstructed commands.

### 13.3 Not performed / not established

- No complete project test suite is verified passing.
- No browser-driven/manual frontend flow was run for this report.
- No live HTTP end-to-end candidate submission or HR status flow was performed.
- Current database verification checked catalog/version/duplicate metadata,
  not a new Application insert.
- Current `unittest` route tests use a fake session and mocked filesystem
  operations; they are not PostgreSQL integration tests.
- No real CV model inference was run in the current manual flow.

---

## 14. Git state and change attribution

### 14.1 State before adding this report

`HEAD` was `bfb90c0` on `phase-1-merged-endpoints-backend`. Current `git status`
reported modified tracked files:

```text
src/.env.example
src/controllers/hr_member_controller.py
src/controllers/job_controller.py
src/helpers/config.py
src/main.py
src/models/db/flow_wise/schema/application.py
src/models/db/flow_wise/schema/job_requirements.py
src/repositories/job_repository.py
src/repositories/posting_repository.py
src/routes/apply_router.py
src/routes/hr_admin_router.py
src/routes/job_router.py
src/schema/applicant_review_schema.py
src/schema/candidate_schema.py
src/schema/hr_member_schema.py
src/schema/job_schema.py
src/schema/posting_schema.py
```

It also reported these untracked paths:

```text
frontend/
src/models/db/flow_wise/alembic/versions/2c5e0822a643_add_application_ats_scoring_fields.py
src/models/db/flow_wise/alembic/versions/74c1d9a83b20_application_candidate_snapshot_jsonb.py
src/models/db/flow_wise/alembic/versions/9e1f4c8b2a71_application_candidate_snapshots.py
src/repositories/dashboard_repository.py
src/routes/dashboard_router.py
src/services/
src/tests/test_application_snapshots.py
src/tests/test_apply_candidate_snapshot.py
src/tests/test_candidate_snapshot_schema.py
src/tests/test_pdf_validation.py
src/tests/test_posting_requirements_schema.py
src/uploads/
```

No current tracked deletion was listed. No commit was created during the
implementation work represented here.

### 14.2 Attribution boundaries

- Session file-touch records confirm the Phase 1 and snapshot implementation
  patched the specific files in Section 4.1 and the listed frontend form/app
  files.
- `frontend/` is untracked, so it has no ordinary tracked baseline diff. The
  session history indicates files were written in the first front-end
  integration and patched later; initial existence for each file cannot be
  established solely from Git.
- `src/main.py`, `src/routes/hr_admin_router.py`, and
  `src/schema/hr_member_schema.py` are dirty relative to `HEAD` but are not in
  the implementation session’s touched-file records. Do not attribute those
  diffs to this candidate snapshot implementation.
- `dashboard_repository.py`, `dashboard_router.py`, `src/uploads/`, and the
  ATS migration were recorded as pre-existing untracked worktree content in an
  earlier checkpoint. Their creation is not attributed here.
- The `2c5e...` ATS migration is in the current database ancestry, but is not
  recorded as a file patched by the JSONB snapshot task.
- A uniqueness migration and staged-flow migration were written as drafts in
  session history but are not in the current tree; exact source and deletion
  commit are unavailable.
- Git history confirms removal commits for staged-CV services/routes/repos,
  listed in Phase 5. No other permanent source deletion attributable to the
  current snapshot implementation is evidenced.

---

## 15. Frontend–backend mapping

| Feature | Frontend file/function | Method and endpoint | Backend route/schema/controller/service | Persistence/response |
|---|---|---|---|---|
| HR login | `app.js` `submitForm("login")`; `api.js` `login()` | POST `/api/v1/hr/auth/login` (form-encoded) | `hr_auth_router.login`; `OAuth2PasswordRequestForm`; `HRAuthController` | HR user/token; `TokenResponse`. |
| HR registration | `app.js` registration submit | POST `/api/v1/hr/auth/register-admin` (JSON `{company,admin}`) | `hr_auth_router.register_admin`; `AdminRegisterRequest`; `HRAuthController` | Companies/HR users; `TokenResponse`. |
| Current HR session | `app.js` `render()` | GET `/api/v1/hr/auth/me` | `hr_auth_router.me`, `get_current_hr` | `HRUser`; `HRUserOut`. |
| Company profile | `renderCompany()` / `submitForm()` | GET/PATCH `/api/v1/hr/admin/company` | `hr_admin_router`; Company schemas/controller/repository | `companies`; `CompanyResponse`. |
| Member management | `renderTeam()`, `openMemberForm()`, `openMemberStatusAction()`, `runMemberAction()` | POST/GET/PATCH `/api/v1/hr/admin/members...`; POST `/active` or `/disable`; DELETE member path | `hr_admin_router`; `MemberCreateRequest`, `MemberUpdateRequest`, `MemberOut`; `HRAdminController` | `hr_users`; page/`MemberOut` or 204. No current decline route. |
| Job-title catalog | `renderTitles()`, `openTitleForm()` | `/api/v1/hr/job-titles` GET/POST/PATCH/DELETE | `hr_member_router`; title schemas; `HRMemberController`; `JobTitleRepository` | `job_titles`; `Page[JobTitleOut]`/`JobTitleOut`/204. |
| Posting list/detail | `renderJobs()`, `openJobDetails()` | GET `/api/v1/hr/postings` or `/api/v1/hr/admin/postings`; detail GET | `hr_member_router`/admin router; `PostingOut`; `HRReviewReader`; `PostingRepository` | `jobs` + optional `job_requirements`; `Page[PostingOut]`/`PostingOut`. |
| Posting create/edit | `renderPostingForm()`, `buildPostingPayload()`, `submitForm()` | POST/PATCH `/api/v1/hr/postings` and `/{job_id}` | `hr_member_router`; `PostingCreateRequest`/`PostingUpdateRequest`; `HRMemberController`; `JobRequirementService` | `jobs` and `job_requirements`; `PostingOut`. Current requirement PATCH bug noted. |
| Publish/close | `handleClick()` | POST `/api/v1/hr/postings/{id}/open` or `/close` | `hr_member_router`; `HRMemberController` | `jobs.status`; `PostingOut`. |
| Public job list/detail | `apply.js` detail loader; public list has no distinct page in current HTML | GET `/api/jobs/public` or `/api/jobs/public/{job_id}` | `job_router`; `JobController`; `JobRepository`; `JobResponse` | Published `jobs`, `job_requirements`, company join; response includes company name/requirements projection. |
| Application link | `app.js` `copyApplicationLink()` | Browser URL `/apply.html?job_id=<id>` (not API) | Static frontend server; no FastAPI static route in current `main.py` | Job ID query string. |
| Candidate application | `apply.js` `candidateDataFromForm()` + submit handler | POST `/api/v1/jobs/{job_id}/apply`, multipart `candidate_data` + `cv_file`, no auth | `candidate_apply_router.apply_for_job`; `CandidateSnapshot`; SQLAlchemy session | Candidate, `cv_files`, `applications`; HTTP 201 with IDs/message. |
| Applicant listing | `app.js` `renderApplicants()` / dashboard loader | GET `/api/v1/hr/postings/{job_id}/applicants` or admin read path | HR routers; `ApplicantSummaryOut`; `HRReviewReader`; `ApplicantRepository` | Application/CV/Candidate; paginated page. |
| Applicant details | `app.js` `openApplicantDetails()` | GET member/admin applicant detail route | HR routers; `ApplicantDetailOut`; `HRReviewReader.get_applicant()` | Application snapshot + legacy candidate brief + CV parse metadata + ATS. |
| Applicant pipeline update | `app.js` applicant-status submit | PATCH `/api/v1/hr/applicants/{id}/status` | `hr_member_router`; `ApplicationStatusUpdateRequest`; `HRMemberController.update_applicant_status()` | `applications.status`; detail response. Controller limits transitions. |
| Historical staged CV parsing | Earlier version of `apply.js` per 2026-11-19 report | POST `/api/cv-files/upload`; POST `/api/v1/cv/process/{file_id}` | Earlier `cv_file_route`/`cv_router`/services, now deleted/not registered | Staged CV and `CvParsed`; not part of current request flow. |

---

## 16. Current-state assessment and next step

### Implemented and verified

- Current database revision is `74c1d9a83b20 (head)`.
- `applications.candidate_snapshot` exists as nullable JSONB.
- All five scalar snapshot columns remain nullable VARCHAR.
- New application route requires a JSON candidate snapshot and stores the
  validated request; Candidate profile reuse does not mutate an existing
  Candidate.
- Education/language keys match the corrected contract; duplicates in
  candidate lists are preserved; portfolio is required in JSON and accepts
  `[]`.
- HR applicant details render snapshot-only submitted values; null ATS and zero
  are handled differently.
- Duplicate requirement query found zero duplicate groups; application
  conflict handling does not choose the first duplicate.
- Focused test set: 22 passed through `unittest`; three changed frontend JS
  files pass `node --check`.

### Implemented but not fully runtime-verified

- HR frontend and API flows are wired in source, but no live browser-driven
  session was run.
- Public job link and page work in source when separately hosted; FastAPI does
  not serve frontend static assets in current `main.py`.
- Current API/database route tests use fakes for application creation; no new
  live candidate application was submitted to PostgreSQL.
- Member response fields currently match `member.id`, but no runtime endpoint
  response check was performed for that dirty working-tree version.
- PDF validation code is exercised through route tests with a fake session;
  no full client-to-database upload was run.

### Investigated but not implemented

- A complete Decline/Reject member workflow is not present.
- CV parsing and staged upload endpoints from the early flow are not active.
- There is no CV download endpoint.
- No end-to-end browser test or full ATS scoring workflow was added.

### Proposed, rejected, or discarded

- `JobRequirement.job_id` unique constraint migration: drafted briefly, not
  retained or applied.
- Automatic duplicate cleanup/merge/first-row selection: explicitly rejected.
- Backfill of candidate JSON snapshots from Candidate profile or parsed CV:
  explicitly disallowed and not performed.
- Removal of the five legacy scalar snapshot columns: not approved and not
  performed.
- Old education aliases `institution`/`year`: rejected; current schema forbids
  that shape.
- Old staged CV parsing implementation: superseded; its relevant routes and
  services were removed in later repository commits.

### Pending and technical debt

- Fix requirement/weight detection in `HRMemberController.update_posting()`
  and add a focused regression test.
- Resolve or document the public link route format and update the stale
  `frontend/README.md`.
- Decide whether the member action is called “Activate” or “Approve”; if a
  Decline workflow is desired, implement matching API and UI only after
  authorization. The current task did not implement it.
- Correct the misleading DELETE-member behavior/label and allow the intended
  pending-member lifecycle; current DELETE calls disable.
- Reconcile the editable email field with `MemberUpdateRequest`, which does
  not accept email.
- Decide whether requirement field-of-study entries need independent
  required/preferred UI controls and whether experience years is in scope.
- Establish and run the complete project test suite in an environment with
  its required dependencies. The `.venv` here has no `pytest`; the focused
  `unittest` command works.
- Keep legacy scalar fields until an explicitly approved follow-up migration
  removes them; do not backfill fabricated history.

### Exact next step

The immediate safe next implementation step is a focused fix/test for
`HRMemberController.update_posting()` using `model_fields_set` before removing
or projecting request fields, because that defect prevents the approved
requirement edit path from reaching `JobRequirementService`. After that,
resolve the member delete/edit contract and stale public application URL
documentation as separate, scoped decisions. No additional database migration
is currently required for the candidate JSONB snapshot.

---

## 17. Historical details not recoverable

The following cannot be responsibly reconstructed from the available sources:

1. The complete contents of the early pasted integration attachments; earlier
   turns appear as `#attachment:Pasted text #1` in history, and those
   attachment files are not available here.
2. The exact original contents/diffs of frontend files before they were
   patched. They are untracked; session records show patch events but not a
   complete baseline snapshot.
3. Exact source and downgrade operations for the 2026-11-19
   `d4c7f5a1b9e2_public_cv_application_payload.py` migration draft. The earlier
   report only summarized its purpose. It is absent from the current graph.
4. The exact deletion/cleanup event for `cv_parsing.py`,
   `cv_parsing_service.py`, the staged-flow migration draft, and
   `frontend/test-cv.pdf`; they are absent now, but no tracked deletion record
   was found for each.
5. The fix response to the `Form` NameError. The failing traceback is
   recoverable; the old route was later deleted, but there is no recorded
   import-fix patch.
6. Whether `2c5e0822a643` and `9e1f4c8b2a71` were first applied by a specific
   assistant/user action. The verified current revision proves they are
   ancestors of the applied revision; the exact intervening operation is not
   in the available turn record.
7. Runtime outcome of a live candidate application, browser flow, member
   activation/disable/delete, or applicant status transition for the exact
   current dirty worktree.
8. Any specific SQLAlchemy relationship-assignment exception: none was found
   in accessible history. Its absence is not evidence that every runtime path
   has been exercised.

No application source, database records, or migration files were changed while
preparing this report. No branch, index, commit, or other Git metadata was
changed; the expected new Markdown file is the only new worktree entry from
this documentation task. Database checks were read-only; tests used fake
sessions/temp files and completed cleanup.
