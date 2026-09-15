# FleetMX Backend

FastAPI monolith — single-tenant, India-only fleet management system.  
Stack: **FastAPI · MySQL (PlanetScale) · Cloudinary · Railway/Render · Plain JWT**  
Architecture ref: PRD §10.4

---

## Project structure

```
backend/
├── app/
│   ├── main.py              ← FastAPI app + router registration
│   ├── config.py            ← All settings from env vars
│   ├── database.py          ← Async SQLAlchemy engine + get_db dependency
│   ├── seed.py              ← Seed the 5 default roles
│   │
│   ├── auth/
│   │   ├── router.py        ← POST /register /login /refresh /logout; GET /me
│   │   ├── schemas.py       ← Pydantic request/response models
│   │   ├── utils.py         ← bcrypt + JWT helpers
│   │   └── dependencies.py  ← get_current_user, require_role(*roles)
│   │
│   ├── user/
│   │   └── models.py        ← User, Role, Driver, RefreshToken ORM models
│   │
│   ├── vehicle/
│   │   ├── models.py        ← Vehicle ORM model
│   │   └── router.py        ← FR-VA-01–03 (Step 2)
│   │
│   ├── trip/                ← Step 3
│   ├── fuel/                ← Step 3
│   ├── maintenance/         ← Step 4
│   ├── compliance/          ← Step 5
│   ├── cost/                ← Step 6
│   └── disposal/            ← Step 7
│
├── alembic/                 ← DB migrations
├── alembic.ini
├── requirements.txt
├── .env.example             ← Copy to .env and fill in values
└── README.md
```

---

## Setup

### 1. Clone and create virtualenv
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env — fill in DATABASE_URL, JWT_SECRET_KEY, Cloudinary keys
```

**DATABASE_URL format for PlanetScale:**
```
mysql+aiomysql://USERNAME:PASSWORD@HOST/DATABASE?ssl_verify_cert=true&ssl_verify_identity=true
```

**Generate JWT_SECRET_KEY:**
```bash
openssl rand -hex 32
```

### 3. Run migrations
```bash
alembic upgrade head
```

### 4. Seed default roles
```bash
python -m app.seed
```

### 5. Start the dev server
```bash
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

---

## Auth flow

| Endpoint | Method | Description |
|---|---|---|
| `/api/v1/auth/register` | POST | Create a user (open in dev, restrict to SuperAdmin in prod) |
| `/api/v1/auth/login` | POST | Email + password → access + refresh tokens |
| `/api/v1/auth/refresh` | POST | Exchange refresh token for new access token |
| `/api/v1/auth/logout` | POST | Revoke refresh token |
| `/api/v1/auth/me` | GET | Current user profile |

All protected endpoints require `Authorization: Bearer <access_token>`.

---

## RBAC

Role is embedded in the JWT claim. Protected routes use `require_role(*roles)`:

```python
from app.auth.dependencies import require_role
from app.user.models import RoleName

@router.post("/vehicles")
async def create_vehicle(
    current_user: User = Depends(require_role(RoleName.ADMIN, RoleName.SUPERADMIN)),
    ...
):
```

Default roles: `Driver`, `Admin`, `Accounts`, `Manager`, `SuperAdmin`

---

## Deployment (Railway / Render)

Set all variables from `.env.example` in the platform dashboard.  
Start command:
```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```
