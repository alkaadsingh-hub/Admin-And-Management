# Modular Monolith Implementation Plan

Refactor the FastAPI backend into a **modular monolith** separated into **`auth`** and **`user`** modules, while keeping all existing endpoints and `uvicorn main:app --reload` working without breaking changes.

## Target Structure

```text
.
├── main.py                    # FastAPI app entrypoint, lifespan (indexes & seed admin), router mounting, GET /
├── core/
│   ├── __init__.py
│   ├── database.py            # MongoDB connection & collections (users, posts, password_resets)
│   ├── security.py            # Password hashing (pwdlib), JWT helpers, OAuth2 scheme
│   ├── email_service.py       # SMTP OTP email sender
│   └── utils.py               # Shared helpers (e.g., valid_object_id)
├── modules/
│   ├── __init__.py
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── router.py          # /auth/login, /auth/forgot-password, /auth/verify-otp, /auth/reset-password
│   │   ├── schemas.py         # ForgotPasswordRequest, VerifyOTPRequest, ResetPasswordRequest
│   │   ├── service.py         # Login, OTP generation/verification, password reset logic
│   │   └── dependencies.py    # get_current_user, get_current_admin
│   └── user/
│       ├── __init__.py
│       ├── router.py          # /user/* and /admin/* user-management routes + user post routes
│       ├── schemas.py         # UserCreate, UserUpdate, ProfileUpdate, ChangePassword, PostCreate
│       ├── service.py         # Admin user CRUD, profile, change-password, and post logic
│       └── models.py          # user_document, post_document, user_response, post_response
├── requirements.txt
└── .env
```

## Module Boundaries

- **`core/`**: Shared infrastructure (DB, hashing/JWT, email, common helpers). Keeps `auth` and `user` free of circular imports.
- **`modules/auth/`**: Authentication, JWT issuance/validation, `password_resets` OTP flow, and auth dependencies (`get_current_user`, `get_current_admin`).
- **`modules/user/`**: Admin user CRUD (`/admin/*`), user profile/password routes (`/user/*`), and user posts (`/user/create-post`, `/user/get-my-posts`).
- **`main.py`**: Initializes FastAPI, creates MongoDB indexes and the default admin on startup, mounts `auth` and `user` routers, and serves `GET /`.

## Migration Steps

1. Create `core/` (`database.py`, `security.py`, `email_service.py`, `utils.py`) from the current root files.
2. Create `modules/auth/` (`schemas.py`, `dependencies.py`, `service.py`, `router.py`) and move auth/OTP/reset logic from `auth.py`, `schemas.py`, and `main.py`.
3. Create `modules/user/` (`models.py`, `schemas.py`, `service.py`, `router.py`) and move admin, user profile, password change, and post logic from `models.py`, `schemas.py`, and `main.py`.
4. Update `main.py` to wire up `lifespan`, `GET /`, and both module routers.
5. Remove the replaced root files (`auth.py`, `database.py`, `email_service.py`, `models.py`, `schemas.py`).
6. Verify imports and confirm all OpenAPI routes match the current API.

## Open Decisions (Before Refactoring)

- Keep all existing routes unchanged, including overlapping `/user/get-profile` vs `/user/get-my-profile` and `/user/update-profile` vs `/user/update-my-profile`? (Default: **yes**, keep for compatibility.)
- Keep `/admin/*` user-management and `/user/*-post` endpoints inside `modules/user/`? (Default: **yes**, to stick to `auth` and `user` modules only.)
