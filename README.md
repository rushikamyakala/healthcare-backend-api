# Healthcare Backend — Django + DRF + PostgreSQL

A REST backend for a healthcare app: users register and log in with JWT, then manage
patients, doctors, and patient–doctor assignments.

**Stack:** Django 6.1 · Django REST Framework 3.18 · djangorestframework-simplejwt 5.5 · PostgreSQL 16 · python-dotenv

---

## Quick start

```bash
# 1. Create & activate a virtual environment
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Create the PostgreSQL database
psql -U postgres -c "CREATE USER healthcare WITH PASSWORD 'change-me' CREATEDB;"
psql -U postgres -c "CREATE DATABASE healthcare_db OWNER healthcare;"

# 3. Configure environment variables
cp .env.example .env                # then edit .env (secret key, DB password)
python -c "import secrets; print(secrets.token_urlsafe(50))"   # use as DJANGO_SECRET_KEY

# 4. Migrate & run
python manage.py migrate
python manage.py createsuperuser    # optional, for /admin/
python manage.py runserver
```

API is now at `http://127.0.0.1:8000/api/`. Run the test suite with `python manage.py test`
(21 tests; needs the `CREATEDB` privilege so Django can create a throwaway test database).

---

## Project structure

```
healthcare_backend/
├── config/           settings (env-driven), root URLs, wsgi/asgi
├── core/             shared base models, permissions, validators, exception handler, tests
├── accounts/         custom User (email login), register / login / refresh / logout / me
├── patients/         Patient model + ViewSet (private to creator)
├── doctors/          Doctor model + ViewSet (shared directory, owner-only edits)
├── mappings/         PatientDoctorMapping model + views
├── Healthcare_API.postman_collection.json
├── .env.example
└── requirements.txt
```

---

## Endpoints

All endpoints except register/login/refresh need `Authorization: Bearer <access_token>`.

### Authentication
| Method | URL | Body | Notes |
|---|---|---|---|
| POST | `/api/auth/register/` | `name`, `email`, `password` | Password checked by Django's validators (min 8 chars, not common, not all-numeric, not similar to name/email) |
| POST | `/api/auth/login/` | `email`, `password` | Returns `tokens.access` + `tokens.refresh` |
| POST | `/api/auth/token/refresh/` | `refresh` | *Extra* — new access token (refresh tokens rotate) |
| POST | `/api/auth/logout/` | `refresh` | *Extra* — blacklists the refresh token |
| GET | `/api/auth/me/` | — | *Extra* — current user |

### Patients — private to the user who created them
| Method | URL |
|---|---|
| POST | `/api/patients/` |
| GET | `/api/patients/` |
| GET / PUT / PATCH / DELETE | `/api/patients/<id>/` |

Fields: `name`*, `date_of_birth`* (YYYY-MM-DD, not in the future), `gender`* (`male`/`female`/`other`),
`phone`*, `blood_group` (`A+`…`O-`), `email`, `address`, `medical_history`. Response also includes computed `age`.

### Doctors — shared directory
| Method | URL |
|---|---|
| POST | `/api/doctors/` |
| GET | `/api/doctors/` (filters: `?specialization=cardiology`, `?search=lee`) |
| GET / PUT / PATCH / DELETE | `/api/doctors/<id>/` |

Fields: `name`*, `specialization`*, `email`* (unique), `phone`*, `license_number`* (unique),
`years_of_experience` (0–70), `hospital`.

### Patient–doctor mappings
| Method | URL | Meaning |
|---|---|---|
| POST | `/api/mappings/` | Body `{"patient": 1, "doctor": 2, "notes": "..."}` |
| GET | `/api/mappings/` | All mappings for your patients |
| GET | `/api/mappings/<patient_id>/` | All doctors assigned to that patient |
| DELETE | `/api/mappings/<mapping_id>/` | Remove one assignment |

---

## Design decisions

- **Email as login.** A custom `User` model (`AUTH_USER_MODEL = "accounts.User"`) uses email as the
  username field, matching the spec's "name, email, password" registration. Emails are stored lowercase,
  so duplicates are caught case-insensitively.
- **Ownership rules.** The spec says `GET /api/patients/` returns patients "created by the authenticated
  user", so every patient query is scoped to `request.user`; another user's patient returns **404**
  (not 403) so IDs aren't leaked. Doctors are "retrieve all", so any logged-in user can read every doctor,
  but only the creator can update or delete one (**403** otherwise).
- **Mappings follow patient ownership.** You can only assign doctors to your own patients, and you only see
  mappings for your own patients. Duplicate assignments are rejected (also enforced by a DB unique
  constraint). Deleting a patient or doctor cascades to its mappings.
- **The `/api/mappings/<id>/` ambiguity.** The spec uses the same URL shape for `GET` (patient id) and
  `DELETE` (mapping id). One view handles both and interprets the id per HTTP method, as specified.
- **Consistent errors.** A custom exception handler (`core/exceptions.py`) returns every error as
  `{"success": false, "status_code": ..., "message": "...", "errors": {field: [...]}}`. Unexpected
  exceptions are logged and returned as a generic 500 — no stack traces leak to clients.
- **Security.** Secrets and DB credentials come only from environment variables (the app refuses to start
  without them). Register/login are rate-limited (`THROTTLE_AUTH`, default 20/min) against brute force.
  Refresh tokens rotate and are blacklisted after use. Production hardening flags switch on when
  `DJANGO_DEBUG=False`.

---

## Testing with Postman

Import `Healthcare_API.postman_collection.json` and run the folders in order (Auth → Patients → Doctors →
Mappings → Cleanup). The Login request saves the JWT into a collection variable automatically, and each
"Create" request saves its new id, so nothing needs copying by hand. Change `base_url` if the server
isn't on `127.0.0.1:8000`.

### curl example
```bash
curl -X POST http://127.0.0.1:8000/api/auth/register/ -H "Content-Type: application/json" \
  -d '{"name":"Jane","email":"jane@example.com","password":"Str0ng!Passw0rd"}'

TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/auth/login/ -H "Content-Type: application/json" \
  -d '{"email":"jane@example.com","password":"Str0ng!Passw0rd"}' | python -c "import sys,json;print(json.load(sys.stdin)['tokens']['access'])")

curl http://127.0.0.1:8000/api/patients/ -H "Authorization: Bearer $TOKEN"
```

### Sample error
```json
{
  "success": false,
  "status_code": 400,
  "message": "name: This field may not be blank.",
  "errors": {
    "name": ["This field may not be blank."],
    "gender": ["\"x\" is not a valid choice."]
  }
}
```
