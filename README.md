# FlowWise

**AI-assisted recruitment backend: CV ingestion, HR workspace, job postings and a candidate application pipeline.**

FastAPI · PostgreSQL 17 · SQLAlchemy 2 (async) · Alembic · JWT + RBAC · Docker

> **Status:** the project is under active refactoring. Read
> [Repository status](#repository-status) before running the start commands —
> the working tree currently needs a small set of fixes before the API boots.

---

## Table of contents

- [Overview](#overview)
- [Features](#features)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [API reference](#api-reference)
- [Roles and permissions](#roles-and-permissions)
- [Getting started](#getting-started)
- [Environment variables](#environment-variables)
- [Database and migrations](#database-and-migrations)
- [Repository status](#repository-status)
- [Cleanup checklist](#cleanup-checklist)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Team](#team)
- [License](#license)

---

## Overview

FlowWise is the backend of a recruitment platform with three actors:

- **Candidates** browse published jobs and submit an application with a CV.
- **HR Members** maintain a job-title catalog, create and publish postings, and
  review applicants through a hiring pipeline.
- **HR Admins** own the company, manage HR Member accounts (create, activate,
  disable, delete) and have read-only oversight of postings and applicants.

The backend is a modular FastAPI service with routers → controllers → repositories,
async SQLAlchemy models and versioned Alembic migrations. Authentication is
JWT-based with a role/company claim set, and every HR request re-loads the user
from the database so approvals, disabling and password changes take effect
immediately.

---

## Features

### Implemented and working

| Feature | Description |
| --- | --- |
| HR Admin registration | Creates a company and its single HR Admin in one transaction, returns a JWT. |
| JWT authentication | Login, `me`, password change; bcrypt hashing, 72-byte rule, dummy-hash comparison against user enumeration, `token_version` invalidation. |
| RBAC | `ADMIN` / `MEMBER` roles, partial unique index enforcing one admin per company, router-level dependencies. |
| HR Member lifecycle | Create (PENDING) → activate / disable / delete, with guards around accounts that own postings. |
| Company profile | Read and update name, description, address, phone, email with uniqueness checks. |
| Job-title catalog | CRUD, case-insensitive uniqueness per company, delete blocked while used by a posting. |
| Postings | Create as DRAFT, edit, publish, close; company-scoped listing with filters and applicant counts. |
| Applicant review | List applicants per posting, applicant detail with parsed CV payload and allowed next statuses, pipeline transitions. |
| Public application | Multipart apply endpoint: find-or-create candidate by email, SHA-256 CV deduplication, application record. |
| CV upload (legacy) | PDF validation (type, size, extractable text) with project-based local storage. |
| Database | Async engine, Alembic migrations, typed enums, JSONB job requirements. |
| Docker | PostgreSQL 17 + pgvector image and pgAdmin via Compose. |

### Partial / needs work

| Feature | State |
| --- | --- |
| Job requirements API | Model, JSONB column and repository exist; no HTTP routes. |
| CV processing | `POST /api/v1/cv/process/{project_id}?file_id=...` extracts the staged CV text and calls the configured generation model, returning parsed JSON or an error signal. |
| CV download | HR receives a `file_path` string but there is no authenticated endpoint to fetch the file. |
| Semantic search / matching | pgvector is available in the database image, but no embedding column, extension setup or matching code exists. |

---

## Tech stack

| Category | Technology |
| --- | --- |
| Framework | FastAPI 0.110.2 |
| ASGI server | Uvicorn 0.29.0 |
| Database | PostgreSQL 17 (`pgvector/pgvector:0.8.0-pg17` image) |
| ORM | SQLAlchemy 2.0.29 (async, `asyncpg` 0.29.0) |
| Migrations | Alembic 1.13.1 |
| Validation / settings | Pydantic 2 + pydantic-settings 2.10.1 |
| Auth | PyJWT 2.9.0, passlib 1.7.4, bcrypt 4.0.1 |
| PDF | PyMuPDF 1.28.2, langchain-community parsers |
| Files | aiofiles 25.1.0, python-multipart 0.0.9 |
| Infrastructure | Docker Compose (PostgreSQL + pgAdmin) |

Runtime target: **Python 3.12** (pin this; 3.13 is not validated with the pinned
dependencies).

---

## Architecture

```mermaid
graph TB
    Client[Web / mobile client] --> API[FastAPI app]
    API --> Router[Routers]
    Router --> Deps[Dependencies: auth, DB session]
    Deps --> Controller[Controllers / services]
    Controller --> Repo[Repositories]
    Repo --> DB[(PostgreSQL 17 + pgvector)]
    Controller --> Storage[(Local CV storage)]
    App[main.py] --> Router
```

Request flow:

1. Router receives the request and resolves dependencies (JWT → `HRUser`, DB session).
2. Controller/service applies business rules and company scoping.
3. Repository builds the SQLAlchemy query and flushes.
4. The controller commits the transaction.
5. Pydantic schema serializes the response.

Design rules the code follows (where it is consistent):

- Every HR lookup is scoped by `company_id`; a foreign resource returns **404**, not 403, so IDs cannot be probed.
- Repositories only `flush()`; controllers own `commit()`/`rollback()`.
- The role in the JWT is never trusted alone — the user is reloaded and checked against `role`, `company_id`, `token_version` and `status`.

---

## Project structure

Current tree (after the cleanup in [Cleanup checklist](#cleanup-checklist)):

```plaintext
project/
├── Docker/
│   ├── docker-compose.yml        # PostgreSQL 17 + pgvector, pgAdmin
│   ├── .env.example
│   └── .gitignore
├── src/
│   ├── main.py                   # FastAPI app, CORS, router registration
│   ├── requirements.txt
│   ├── .env.example
│   ├── assets/                   # legacy CV storage (assets/files/{project_id}/)
│   ├── controllers/              # business logic
│   │   ├── Base_controller.py
│   │   ├── application_controller.py
│   │   ├── cv_controller.py
│   │   ├── project_controller.py
│   │   ├── process_controller.py
│   │   ├── hr_auth_controller.py
│   │   ├── hr_admin_controller.py
│   │   └── hr_member_controller.py
│   ├── helpers/                  # config, security, RBAC, errors, time utils
│   ├── models/
│   │   ├── db/
│   │   │   ├── connection_database.py
│   │   │   └── flow_wise/
│   │   │       ├── alembic/      # env.py + versions/
│   │   │       └── schema/       # SQLAlchemy models
│   │   └── enums/
│   ├── repositories/             # data access
│   ├── routes/                   # API routers
│   ├── schema/                   # Pydantic request/response models
│   └── tests/                    # unit and route tests
├── .gitignore
├── LICENSE
└── README.md
```

Runtime uploads do **not** belong under `src/`. The target is a single gitignored
`data/` directory outside the package (see the cleanup checklist).

---

## API reference

Base URL: `http://localhost:8000`. Interactive docs: `/docs`, `/redoc`.

### Health

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/` | none | Welcome message. |

### HR authentication — `/api/v1/hr/auth`

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/register-admin` | none | Create a company + its ADMIN. Controlled by `ALLOW_ADMIN_REGISTRATION`. |
| POST | `/login` | none | OAuth2 password form; `username` = email. Returns JWT + role. |
| GET | `/me` | any HR | Current account. |
| POST | `/change-password` | any HR | Verify current password, bump `token_version`, return a new JWT. |

### HR Admin — `/api/v1/hr/admin`

All routes require `role = admin`.

| Method | Path | Description |
| --- | --- | --- |
| GET | `/company` | Own company profile. |
| PATCH | `/company` | Update profile (name/email uniqueness enforced). |
| POST | `/members` | Create a MEMBER account (starts PENDING). |
| GET | `/members` | Paginated members; `status`, `search`, `limit`, `offset`. |
| GET | `/members/{member_id}` | Member detail. |
| PATCH | `/members/{member_id}` | Update name/email; sending `password` resets it and invalidates sessions. |
| POST | `/members/{member_id}/active` | PENDING → ACTIVE. |
| POST | `/members/{member_id}/disable` | ACTIVE → DISABLED. |
| DELETE | `/members/{member_id}` | Delete; refused if the member owns jobs. |
| GET | `/jobs` | Read-only jobs list (with applicant counts). |
| GET | `/jobs/{job_id}` | Read-only job detail. |
| GET | `/jobs/{job_id}/applications` | Application list for a job. |
| GET | `/applications/filter-options?job_id={job_id}` | Applicant filter metadata. |
| GET | `/applications/{application_id}` | Application detail incl. parsed CV. |

### HR Member — `/api/v1/hr`

Requires `member` or `admin`.

| Method | Path | Description |
| --- | --- | --- |
| POST | `/job-titles` | Create a job title. |
| GET | `/job-titles` | List (search, pagination). |
| GET | `/job-titles/{title_id}` | Detail. |
| PATCH | `/job-titles/{title_id}` | Update. |
| DELETE | `/job-titles/{title_id}` | Delete; blocked while used by a job. |
| POST | `/jobs` | Create a job as DRAFT. |
| GET | `/jobs` | List; `status`, `job_title_id`, `mine`, pagination. |
| GET | `/jobs/{job_id}` | Detail. |
| PATCH | `/jobs/{job_id}` | Update; closed jobs are immutable. |
| POST | `/jobs/{job_id}/open` | Publish. |
| POST | `/jobs/{job_id}/close` | Close. |
| GET | `/jobs/{job_id}/applications` | Applications; `status`, pagination. |
| GET | `/applications/filter-options?job_id={job_id}` | Applicant filter metadata. |
| GET | `/applications/{application_id}` | Application detail. |
| PATCH | `/applications/{application_id}` | Move forward in the pipeline or reject (body: `status`). |

Pipeline: `not_received → received → screened → shortlisted → interview → offer → hired`,
with `rejected` allowed at any non-final step. `hired` and `rejected` are terminal.

### Public jobs — `/api/v1/jobs`

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/api/v1/jobs` | none | Published jobs; `limit`, `offset`. |
| GET | `/api/v1/jobs/{job_id}` | none | Published job detail. |
| POST | `/{job_id}/applications` | none | Multipart application: `candidate_data` (reviewed candidate JSON) and `file_id` (returned by `POST /api/v1/cv/upload/{job_id}`). Creates/reuses candidate by email, deduplicates CV by SHA-256, creates an application. |

### CV — `/api/v1/cv`

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/upload/{project_id}` | none | Validate a PDF CV and store it under the project folder. The apply flow calls this with the job id and passes the returned `file_id` to the apply endpoint. |
| POST | `/process/{project_id}` | none | Extract and parse a staged CV; pass `file_id` as a query parameter. |

### Jobs (consolidated)

The old `/api/jobs` CRUD router was removed. Its functionality now lives in two
places: company-scoped lifecycle under `/api/v1/hr/jobs` (HR Member and Admin),
and the read-only published feed under `/api/v1/jobs` (public). There is a single
`jobs` table and a single `JobRepository`; a job has exactly one requirement row,
enforced by a unique index on `job_requirements.job_id`.

---

## Roles and permissions

| Capability | Public | Member | Admin |
| --- | --- | --- | --- |
| Browse published jobs | yes | yes | yes |
| Apply to a job | yes | yes | yes |
| Manage job titles / jobs | no | yes | yes |
| Review applicants and move pipeline | no | yes | yes |
| Read jobs / applicants (oversight) | no | yes | yes |
| Manage company profile | no | no | yes |
| Create / activate / disable / delete members | no | no | yes |
| Register a new company | controlled by `ALLOW_ADMIN_REGISTRATION` | — | — |

---

## Getting started

### Prerequisites

- Python 3.12
- Docker + Docker Compose
- Git

### 1. Clone and create an environment

```bash
git clone https://github.com/ahmedmontaser123/flow_wise_platform.git
cd flow_wise_platform/project

python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r src/requirements.txt
```

### 2. Configure environment files

```bash
cp src/.env.example src/.env
cp Docker/.env.example Docker/.env
```

Edit both files; the database credentials must match. See
[Environment variables](#environment-variables).

### 3. Start the database

```bash
docker compose --env-file src/.env -f Docker/docker-compose.yml up -d
docker compose --env-file src/.env -f Docker/docker-compose.yml ps
```

- PostgreSQL: `localhost:5432`
- pgAdmin: `http://localhost:5050`

### 4. Apply migrations

Run from the repository root — the Alembic config uses a path relative to the
working directory:

```bash
alembic -c src/models/db/flow_wise/alembic.ini upgrade head
```

> The configuration in `src/models/db/flow_wise/alembic.ini` points at
> `script_location = src/models/db/flow_wise/alembic`. Running `alembic` from
> inside that folder (as older docs suggested) will not find the scripts.

### 5. Run the API

From the repository root:

```bash
uvicorn main:app --app-dir src --reload --host 0.0.0.0 --port 8000
```

- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### 6. Stop

```bash
docker compose --env-file src/.env -f Docker/docker-compose.yml down
# add -v to delete the database volume
```

---

## Environment variables

`src/.env` (read by `helpers/config.py` and `helpers/hr_auth_settings.py`):

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `POSTGRES_USER` | yes | — | Database user. |
| `POSTGRES_PASSWORD` | yes | — | Database password. |
| `POSTGRES_DB` | yes | — | Database name. |
| `POSTGRES_HOST` | no | `localhost` | Database host. |
| `POSTGRES_PORT` | no | `5432` | Database port. |
| `PGADMIN_DEFAULT_EMAIL` | yes* | — | pgAdmin login (not used by the API). |
| `PGADMIN_DEFAULT_PASSWORD` | yes* | — | pgAdmin password (not used by the API). |
| `PGADMIN_PORT` | no | `5050` | pgAdmin port (not used by the API). |
| `CHUNK_SIZE` | no | `512000` | Upload stream chunk size in bytes. |
| `JWT_SECRET_KEY` | yes | — | Signing key, minimum 32 chars. Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `JWT_ALGORITHM` | no | `HS256` | JWT algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | `60` | Access-token lifetime. |
| `ALLOW_ADMIN_REGISTRATION` | no | `true` | Set to `false` once real companies exist. |
| `CV_STORAGE_PATH` | no | `../data_storage/cv_files` | CV storage directory (see the cleanup checklist). |

\* Required by the current `Settings` model even though only Docker uses them;
merge them into one settings class and drop the requirement.

`Docker/.env` only needs the five `POSTGRES_*` / `PGADMIN_*` values used by Compose.

Unused leftovers still present in `src/.env`: `GROQ_API_KEY`, `GROQ_API_URL`,
`COHERE_*`, `HUGGINGFACE_*`, `GENERATION_*`, `INPUT_MAX_CHARACTER`,
`MAX_OUTPUT_TOKENS`, `TEMPERATURE`. Nothing reads them; remove or restore the
LLM pipeline.

> Never commit `.env` files. They are ignored by `.gitignore`; only
> `.env.example` belongs in git.

---

## Database and migrations

Models live in `src/models/db/flow_wise/schema/`; migrations in
`src/models/db/flow_wise/alembic/versions/`.

Current revision chain:

```plaintext
0db38c0491ba  initial schema
   └── bdf653dcab64  applications cleanup + unique (cv_file_id, job_id)
          └── aa7da30d5100  job_requirements → JSONB schema_definition
                 └── c3f1a9e7b2d4  HR RBAC, one-admin index, job_titles, jobs.job_title_id
```

Commands (from the repository root):

```bash
alembic -c src/models/db/flow_wise/alembic.ini current
alembic -c src/models/db/flow_wise/alembic.ini upgrade head
alembic -c src/models/db/flow_wise/alembic.ini revision --autogenerate -m "describe change"
alembic -c src/models/db/flow_wise/alembic.ini downgrade -1
```

Known schema gaps to fix before relying on a fresh database:

- `cv_files.file_hash` is used by the application but is missing from every migration.
- `companies.email` is unique in the model but not in the initial migration.
- Enum columns store the Python member **name** (`PUBLISHED`), so compare against
  enum members, never against `.value` strings.
- `job_requirements` has no unique constraint on `job_id`, although the code
  treats it as one requirement per job.

---

## Repository status

The backend is organized as routers → controllers → repositories:

- Public application submission lives in `controllers/application_controller.py`;
  the router only parses the request, schedules ATS scoring and shapes the
  response.
- CV storage, hashing and path-safety helpers live in `helpers/cv_storage.py` and
  are shared by the application and CV routers.
- The legacy unauthenticated `/api/candidates` API and the broken candidate
  dashboard router were removed.

Install `src/requirements.txt` before running. Optional heavy dependencies
(`spacy`, `torch`) are only needed by the ATS/parsing tests and features.

---

## Cleanup checklist

### Already removed

- [x] Legacy unauthenticated `/api/candidates` router, plus its controller and
      service (`routes/candidate_route.py`, `controllers/candidate_controller.py`,
      `controllers/candidate_services.py`).
- [x] Broken dashboard router and repository
      (`routes/dashboard_router.py`, `repositories/dashboard_repository.py`).

### Delete — dead or broken

- [ ] `src/assets/files/{project_id}/` — literal placeholder folder.
- [ ] Every `__pycache__/` directory.
- [ ] `uploads/cvs/*.pdf` — real candidate CVs are tracked in git. Remove them,
      add `uploads/` to `.gitignore`, and purge them from history if the repo was
      ever public.
- [ ] Commit the already-deleted `HR_INTEGRATION.md` and `project_structure.txt`.

### Delete — after consolidating on the newer stack

- [ ] Duplicate HR repositories: `repositories/company_repository.py`,
      `repositories/hr_users_repository.py` and their schemas.
- [ ] `cv_parsed_repository.py` if CV parsing is moved fully onto the application
      flow.
- [ ] `job_requirement_repository.py` unless the requirements API is added.
- [ ] `repositories/__init__.py` (it eagerly imports every repository).
- [ ] Decide on `.vscode/settings.json`: it is tracked while `.vscode/` is
      gitignored.

### Add

- [ ] `.gitattributes` with `* text=auto eol=lf`, then `git add --renormalize .`.
- [ ] `pyproject.toml` (deps, `ruff`, `pytest` with `pythonpath = ["src"]`).
- [ ] `uploads/`, `data/`, `*.pdf` runtime storage to `.gitignore`.
- [ ] An app `Dockerfile` and a healthcheck on the database service.
- [ ] `GET /health` / `GET /ready` with a database ping.
- [ ] An authenticated, company-scoped CV download endpoint.
- [x] Public job list/detail endpoints backed by `JobStatus.PUBLISHED`.

---

## Roadmap

- [x] Foundation — schema, models, repositories, configuration.
- [x] HR authentication and RBAC (company, admin, members).
- [x] Job-title catalog and job lifecycle.
- [x] Applicant review and hiring pipeline.
- [x] Public application endpoint.
- [x] CV ingestion and PDF validation.
- [x] Consolidate the job APIs and the CV storage layer.
- [ ] CV text extraction and structured parsing (NuExtract / LLM providers).
- [ ] Embeddings and semantic search with pgvector.
- [ ] Job–candidate matching engine with weighted requirements.
- [ ] Analytics dashboard and pipeline metrics.
- [ ] Automated tests, CI and containerised API.

---

## Contributing

1. Fork the repository.
2. Create a branch: `git checkout -b feature/your-feature`.
3. Follow PEP 8 and the existing router → controller → repository layering.
4. Scope every HR query by `company_id`.
5. Add a migration for every schema change and test it against a fresh database.
6. Write tests for new behaviour.
7. Open a pull request.

---

## Team

| Contributor | GitHub |
| --- | --- |
| ahmedmontaser123 | [@ahmedmontaser123](https://github.com/ahmedmontaser123) |
| mohossam123322-ui | [@mohossam123322-ui](https://github.com/mohossam123322-ui) |
| saif-yousry | [@saif-yousry](https://github.com/saif-yousry) |
| ah3asef | [@ah3asef](https://github.com/ah3asef) |
| Mostafa Abdelkader | [@MostafaAbdelkader](https://github.com/MostafaAbdelkader) |
| Abobakr | [@Abobakr](https://github.com/Abobakr) |

---

## License

Apache License 2.0 — see [LICENSE](LICENSE).

```text
Copyright 2026 FlowWise Contributors

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
```
