# Personal Expense Tracker

A web-based Personal Expense Tracker built with Python, Flask, and PostgreSQL. It helps users record, manage, and monitor their daily expenses through a simple dashboard.

## 🚀 Live Application

**[Open Personal Expense Tracker](https://personal-expense-tracker-production-dd3ad550.up.railway.app/#dashboard)**

## 📂 GitHub Repository

[Personal Expense Tracker – GitHub](https://github.com/Mahesbiradar/personal-expense-tracker)

## ✨ Features

- Add and manage expenses.
- View recorded expenses.
- Update and delete expense records.
- Organize expenses by category.
- View expense summaries on the dashboard.
- Store expense data in PostgreSQL.
- Automated tests using pytest.
- Continuous Integration using GitHub Actions.
- Production deployment using Railway.

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web framework |
| SQLAlchemy | Database interaction |
| PostgreSQL | Relational database |
| HTML, CSS, JavaScript | Frontend |
| pytest | Automated testing |
| Git & GitHub | Version control and collaboration |
| GitHub Actions | CI automation |
| Railway | Cloud deployment |

## 💻 Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/Mahesbiradar/personal-expense-tracker.git
cd personal-expense-tracker
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root using `.env.example` as your reference.

Configure the required application settings, including:

- `APP_NAME`
- `APP_ENV`
- `DEBUG`
- `DATABASE_URL`

Set `DATABASE_URL` to your local PostgreSQL database connection string.

**Important:** Never commit your `.env` file or database credentials to GitHub.

### 5. Initialize the database tables

```bash
python -m app.models
```

### 6. Start the application

```bash
python run.py
```

Open the local application in your browser at:

```text
http://127.0.0.1:5000
```

## 🧪 Run Tests

Execute the automated test suite:

```bash
python -m pytest -v
```

## ⚙️ Continuous Integration

GitHub Actions automatically runs the test suite when changes are pushed to `main` or a pull request targets `main`.

The CI workflow provisions a PostgreSQL service, installs dependencies, and executes the automated tests.

## ☁️ Deployment

The application is deployed on **Railway** and connected to a production PostgreSQL database.

Live URL:

https://personal-expense-tracker-production-dd3ad550.up.railway.app/

## 👨‍💻 Project Status

**Deployed and operational.**

- Backend and frontend implemented.
- PostgreSQL database integrated.
- Automated tests passing in GitHub Actions.
- Production deployment successful.
- Production database persistence verified.

---

Built as a hands-on project to practice Python backend development, Git, GitHub collaboration, CI/CD, and cloud deployment.