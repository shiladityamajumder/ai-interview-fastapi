# AI Interview Platform Backend

A scalable FastAPI backend for an AI-powered interview platform.  
Features CV parsing, AI-driven interviews, candidate evaluation, and subscription management.


## Project Structure

```text
📦 backend
 ┣ 📂api/                # FastAPI routes (organized by feature)
 ┃ ┣ 📂v1/               # Versioned API endpoints
 ┃ ┃ ┣ 📜auth.py         # Authentication routes (login, signup, OTP, etc.)
 ┃ ┃ ┣ 📜users.py        # User management routes
 ┃ ┃ ┣ 📜candidates.py   # Candidate-specific APIs
 ┃ ┃ ┣ 📜companies.py    # Company-specific APIs
 ┃ ┃ ┣ 📜interviews.py   # Interview management APIs
 ┃ ┃ ┣ 📜payments.py     # Payment handling APIs
 ┃ ┃ ┣ 📜subscriptions.py# Subscription plans APIs
 ┃ ┃ ┣ 📜cv_parser.py    # Resume/CV parsing APIs
 ┃ ┃ ┗ 📜admin.py        # Admin-specific routes
 ┃ ┗ 📜routers.py        # Central API router include
 ┣ 📂cache/              # Redis & caching utilities
 ┣ 📂constants/          # Constant values, enums, messages, and validators
 ┣ 📂core/               # Core application config & middleware
 ┃ ┣ 📜config.py         # Application settings
 ┃ ┣ 📜database.py       # Database session/engine setup
 ┃ ┣ 📜security.py       # Security utilities (JWT, hashing, etc.)
 ┃ ┣ 📜exceptions.py     # Custom exception handling
 ┃ ┣ 📜logging.py        # Logging configuration
 ┃ ┣ 📜middleware.py     # Global middleware
 ┃ ┗ 📜events.py         # Lifecycle events (startup/shutdown)
 ┣ 📂crud/               # Database CRUD operations per module
 ┣ 📂docs/               # Developer documentation (API & setup guides)
 ┣ 📂logs/               # Application log files
 ┣ 📂migrations/         # Alembic database migration files
 ┣ 📂models/             # SQLAlchemy ORM models
 ┣ 📂prompts/            # AI-related system, CV parsing & interview prompts
 ┣ 📂schemas/            # Pydantic schemas (request/response validation)
 ┣ 📂scripts/            # Utility scripts (DB seed, migrations, test data)
 ┣ 📂services/           # Business logic services (AI, payment, email, SMS, etc.)
 ┣ 📂static/             # Static assets (CSS, JS, images)
 ┣ 📂tasks/              # Background tasks & Celery workers
 ┣ 📂templates/          # Jinja2 templates for emails & web pages
 ┣ 📂tests/              # Unit & integration tests
 ┣ 📂utils/              # Helper functions (e.g., email formatting)
 ┣ 📜main.py             # Application entrypoint (FastAPI app)
 ┣ 📜requirements.txt    # Python dependencies
 ┣ 📜docker-compose.yml  # Docker multi-container setup
 ┣ 📜Dockerfile          # Docker build file
 ┣ 📜alembic.ini         # Alembic migration config
 ┣ 📜.env.example        # Example environment variables
 ┣ 📜README.md           # Project documentation
```

## ✨ Features
- 🔐 Authentication (JWT, OTP, email verification)
- 👤 Candidate & Company Management
- 📄 CV Parsing with AI (powered by GPT models)
- 🤖 AI-Driven Interview Questions & Evaluation
- 💳 Payments & Subscription Plans
- 📊 Interview Analytics & Reports
- 📬 Email, SMS & WhatsApp Notifications
- 🗄️ Background Tasks with Celery & Redis


## 🛠 Tech Stack
- **Backend Framework**: [FastAPI](https://fastapi.tiangolo.com/)
- **Database**: PostgreSQL + SQLAlchemy ORM
- **Migrations**: Alembic
- **Cache/Queue**: Redis + Celery
- **Authentication**: JWT, OAuth2, OTP
- **AI Integration**: OpenAI GPT (CV parsing, interview evaluation)
- **Containerization**: Docker & Docker Compose
- **Testing**: Pytest


## Setup Instructions
This project is built using FastAPI. Follow the instructions below to set up the development environment on Windows, macOS, or Ubuntu.

### Prerequisites
- **Python**: Version 3.8 or higher
- **Git**: To clone the repository
- **Virtualenv**: To create isolated Python environments
- **Pip**: Python package manager
- **Database**: Ensure a compatible database (e.g., PostgreSQL, SQLite) is installed if specified in the project settings.

### Step 1: Clone the Repository
Clone the project repository from Bitbucket:
```bash
git clone https://github.com/shiladityamajumder/ai-interview-fastapi
cd ai-interview-fastapi
```
### Step 2: Set Up a Virtual Environment

#### On Windows
1. Install `virtualenv` if not already installed:
   ```bash
   pip install virtualenv
   ```
2. Create a virtual environment:
   ```bash
   python -m virtualenv venv
   ```
3. Activate the virtual environment:
   ```bash
   venv\Scripts\activate
   ```

#### On macOS/Ubuntu
1. Install `virtualenv` if not already installed:
   ```bash
   pip3 install virtualenv
   ```
2. Create a virtual environment:
   ```bash
   python3 -m virtualenv venv
   ```
3. Activate the virtual environment:
   ```bash
   source venv/bin/activate
   ```

### Step 3: Install Dependencies
Install the project dependencies listed in `requirements.txt`:
```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables
1. Create a `.env` file in the project root directory (if not already present).
2. Add necessary environment variables (e.g., database credentials, API keys for GPT-4 integration). 

### Step 5: Run migrations
alembic upgrade head

### Step 6: Start the server
uvicorn main:app --reload


## 👨‍💻 Author & Contact
- **Author**: Shiladitya Majumder  
- 📧 **Email**: [shiladityamajumder07@gmail.com](mailto:shiladityamajumder07@gmail.com)  
- 🐙 **GitHub**: [shiladityamajumder](https://github.com/shiladityamajumder)  
- 💼 **LinkedIn**: [Shiladitya Majumder](https://www.linkedin.com/in/shiladitya-majumder/)  
- ✍️ **Medium**: [@shiladityamajumder](https://shiladityamajumder.medium.com/)  