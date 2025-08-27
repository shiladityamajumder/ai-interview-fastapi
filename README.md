# AI Interview Platform Backend

A scalable FastAPI backend for an AI-powered interview platform.  
Features CV parsing, AI-driven interviews, candidate evaluation, and subscription management.

## Setup

1. Create a virtual environment: `python3 -m venv venv`
2. Activate the virtual environment: `source venv/bin/activate`
3. Install dependencies: `pip install -r requirements.txt`
4. Configure environment variables in `.env` (copy from `.env.example`)
5. Run migrations: `alembic upgrade head`
6. Start the server: `uvicorn main:app --reload`

## Project Structure

backend/
│── api/                      # All FastAPI routes (REST APIs)
│   ├── __init__.py
│   └── v1/                   # Versioned API (v1)
│       ├── __init__.py
│       ├── auth.py           # Login, register, JWT tokens
│       ├── users.py          # User management (admins, recruiters, interviewers)
│       ├── candidates.py     # Candidate-specific APIs (profile, resumes, history)
│       ├── companies.py      # Company APIs (jobs, teams, recruiters)
│       ├── interviews.py     # Schedule, run, fetch AI-driven interviews
│       ├── cv_parser.py      # Resume parsing endpoints
│       ├── subscriptions.py  # Subscription management (plans, renewals, billing)
│       ├── payments.py       # Payment webhooks & APIs
│       └── admin.py          # Admin panel routes (superuser only)
│
│── core/                     # Core system utilities
│   ├── __init__.py
│   ├── config.py             # Settings loader (dotenv, env vars, etc.)
│   ├── database.py           # SQLAlchemy DB session setup
│   ├── security.py           # JWT, password hashing, RBAC utilities
│   ├── logging.py            # Logging configuration
│   ├── middleware.py         # Custom middlewares (CORS, request timing, etc.)
│   └── exceptions.py         # Custom exception handlers
│
│── crud/                     # CRUD layer (DB queries separated from services)
│   ├── __init__.py
│   ├── user_crud.py
│   ├── candidate_crud.py
│   ├── company_crud.py
│   ├── interview_crud.py
│   ├── cv_crud.py
│   ├── subscription_crud.py
│   └── payment_crud.py
│
│── models/                   # SQLAlchemy ORM models
│   ├── __init__.py
│   ├── user.py               # Users (admin, recruiter, interviewer, candidate)
│   ├── candidate.py          # Candidate details (resume, profile)
│   ├── company.py            # Company info, recruiters, job postings
│   ├── interview.py          # AI interview sessions, transcripts, results
│   ├── cv.py                 # Parsed CV storage (raw + structured)
│   ├── subscription.py       # Subscription plans and user-company mapping
│   └── payment.py            # Payment records, invoices, transactions
│
│── schemas/                  # Pydantic models (data validation & serialization)
│   ├── __init__.py
│   ├── user.py
│   ├── candidate.py
│   ├── company.py
│   ├── interview.py
│   ├── cv.py
│   ├── subscription.py
│   └── payment.py
│
│── services/                 # Business logic & integrations
│   ├── __init__.py
│   ├── ai_interview.py       # AI-driven interview orchestration (Q&A)
│   ├── ai_cv_parser.py       # AI + NLP CV parsing service
│   ├── ai_evaluator.py       # Candidate scoring, ranking, feedback
│   ├── subscription_service.py # Subscription management logic
│   ├── payment_gateway.py    # Payment integration (Stripe, Razorpay, etc.)
│   ├── email_service.py      # Email notifications (SendGrid, SES, etc.)
│   └── sms_whatsapp.py       # WhatsApp/SMS notifications
│
│── prompts/                  # AI prompt engineering (LLM prompts)
│   ├── __init__.py
│   ├── cv/                   # CV parsing prompts
│   │   └── parsing_prompts.py
│   ├── interview/            # Interview question generation prompts
│   │   └── questions_prompts.py
│   ├── evaluation/           # Candidate evaluation prompts
│   │   └── scoring_prompts.py
│   └── common/               # Shared prompts (system, fallback)
│       └── system_prompts.py
│
│── tasks/                    # Celery background tasks
│   ├── __init__.py
│   ├── interview_tasks.py    # Async interview scoring, transcription
│   ├── cv_tasks.py           # Async CV parsing jobs
│   ├── subscription_tasks.py # Async billing, renewal checks
│   └── analytics_tasks.py    # Reporting, usage analytics
│
│── cache/                    # Redis caching utils
│   ├── __init__.py
│   ├── redis_config.py
│   └── cache_utils.py
│
│── migrations/               # Alembic migrations
│   ├── __init__.py
│   ├── env.py
│   ├── config/               # Migration configs
│   │   ├── development.ini
│   │   └── production.ini
│   ├── templates/            # Alembic templates
│   │   ├── script.py.mako
│   │   └── custom.py.mako
│   └── versions/             # Auto-generated migration scripts
│       ├── __init__.py
│       └── .gitkeep
│
│── logs/                     # Log files
│   ├── __init__.py
│   └── .gitkeep
│
│── tests/                    # Unit & integration tests
│   ├── __init__.py
│   ├── test_auth.py
│   ├── test_users.py
│   ├── test_candidates.py
│   ├── test_companies.py
│   ├── test_interviews.py
│   ├── test_cv_parser.py
│   ├── test_subscriptions.py
│   ├── test_payments.py
│   ├── test_tasks.py
│   └── test_migrations.py
│
│── scripts/                  # One-off scripts
│   ├── __init__.py
│   ├── seed_db.py            # Seed initial data
│   ├── migrate_db.py         # Manual migration helper
│   └── generate_test_data.py # Generate dummy resumes/interviews
│
│── docs/                     # Documentation
│   ├── api.md                # API documentation
│   ├── architecture.md       # System design documentation
│   └── setup.md              # Setup guide
│
│── static/                   # Static files (served via CDN/Nginx in prod)
│   ├── css/.gitkeep
│   ├── js/.gitkeep
│   └── images/.gitkeep
│
│── templates/                # Jinja2 templates (emails, dashboards, etc.)
│   ├── base.html
│   ├── dashboard.html
│   └── interview.html
│
│── .env                      # Local env variables
│── .env.example              # Example env file
│── .gitignore
│── alembic.ini               # Alembic config
│── requirements.txt          # Python dependencies
│── main.py                   # FastAPI entrypoint
│── Dockerfile
│── docker-compose.yml
└── README.md


