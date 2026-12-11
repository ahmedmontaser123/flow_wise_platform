# FlowWise HR frontend

This is a static HTML, CSS, and vanilla JavaScript frontend for the existing FastAPI HR API.

## Run it

1. Start the backend from the repository's `src` directory:

   ```powershell
   uvicorn main:app --reload --host 127.0.0.1 --port 8000
   ```

2. In a separate PowerShell window, from the repository root, serve the frontend:

   ```powershell
   python -m http.server 5500 --directory frontend
   ```

3. Open `http://localhost:5500`.

The frontend defaults to `http://localhost:8000` for the API. To point it elsewhere, define `window.FLOWWISE_API_URL` before loading `js/app.js` in `index.html`.

## Candidate applications

The backend serves the public application page and its assets. After starting the backend, open:

```text
http://localhost:8000/apply/{published_job_id}
```

The page fetches the published job, uploads the PDF CV through the CV upload endpoint, and submits only the candidate-reviewed form after the candidate explicitly selects **Submit application**.

## Endpoint integration

- **Authentication:** `POST /api/v1/hr/auth/register-admin`, `POST /api/v1/hr/auth/login`, `GET /api/v1/hr/auth/me`, and `POST /api/v1/hr/auth/change-password`.
- **Company:** `GET` and `PATCH /api/v1/hr/admin/company`.
- **Team:** `POST` and `GET /api/v1/hr/admin/members`, `GET` and `PATCH /api/v1/hr/admin/members/{member_id}`, plus the activate, disable, and delete member actions.
- **Job titles:** `POST` and `GET /api/v1/hr/job-titles`, and `GET`, `PATCH`, and `DELETE /api/v1/hr/job-titles/{title_id}`.
- **Jobs:** `POST` and `GET /api/v1/hr/jobs`, `GET` and `PATCH /api/v1/hr/jobs/{job_id}`, and the `/open` and `/close` actions. Admin job lists/details use `/api/v1/hr/admin/jobs` and its read-only detail routes. The Admin's mutation calls use `/api/v1/hr/...`; the current `require_member` dependency accepts Admins as well as Members.
- **Applications:** list/detail reads use `/api/v1/hr/jobs/{job_id}/applications` and `/api/v1/hr/applications/{application_id}` for Members, or the corresponding `/api/v1/hr/admin/...` oversight routes for Admins. Filter metadata uses `/api/v1/hr/applications/filter-options?job_id=...`. Status changes use `PATCH /api/v1/hr/applications/{application_id}` with a `status` body for either role because the actual authorization dependency permits both.

## Backend behavior and limitations

- Authentication uses `POST /api/v1/hr/auth/register-admin` and form-encoded `POST /api/v1/hr/auth/login`. Tokens are kept in `sessionStorage` only until the API-provided expiry.
- Company and member administration use the existing `/api/v1/hr/admin/...` endpoints.
- Job titles, jobs, and applicant status changes use `/api/v1/hr/...`; the current `require_member` dependency accepts both member and admin accounts.
- Applicant reads for Admins use the admin oversight routes. Job and applicant lists respect `items`, `total`, `limit`, and `offset`.
- Dashboard metrics are calculated from all pages returned by the existing job and applicant endpoints. Applicant detail calls are limited to four concurrent job requests.
- The public job feed is `GET /api/v1/jobs` (list) and `GET /api/v1/jobs/{job_id}` (detail); it is not part of the HR job workflow.
- `POST /api/v1/cv/upload/{job_id}` stages a public PDF CV under `src/assets/files/{job_id}/` without creating an Application. `POST /api/v1/jobs/{job_id}/applications` then receives the returned `file_id` plus the reviewed `candidate_data`, resolves the staged file, and creates the Application. The CV is uploaded when the candidate submits the form.
- The API returns a local `cv_file_path` but has no CV download endpoint; the frontend intentionally does not expose it as a link.
- Candidate application URLs use `/apply/{job_id}`. Only published jobs can be opened or submitted.
- HR can copy each published job's candidate application URL from the Job Postings table or posting details.
- HR jobs accept optional role requirements through the existing `JobRequirement.schema_definition` JSONB field, with matching weight stored separately. The job form supports responsibilities, additional requirements, experience ranges, education, and required/preferred skills. These values are returned by the existing HR job list/detail/create/update endpoints; no CV parsing or ATS matching is performed.
- The API does not expose dedicated analytics or activity endpoints. Dashboard data is based only on returned postings and applicant records; no synthetic activity or sample metrics are displayed.
