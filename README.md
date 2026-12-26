# EdgeGen AI

**Generate. Stress-Test. Discover.**

EdgeGen AI is a local functional-testing platform designed for academic demonstrations. It transforms reviewed schemas into reproducible synthetic datasets and functional test scenarios, executes them against bundled applications, and captures test evidence, execution results, and coverage metrics.

---

## Features

- **Synthetic Data Generation:** Generate reproducible fictional datasets from reviewed schemas.
- **Schema Management:** Define and manage structured data schemas.
- **Functional Scenario Generation:** Create test scenarios based on application requirements.
- **Local Test Execution:** Execute functional tests against bundled sample applications.
- **Evidence & Reporting:** Record execution results, test evidence, and coverage.
- **Reproducibility:** Re-run test scenarios using consistent configurations and datasets.

---

## Getting Started

### Prerequisites

Ensure the following dependencies are installed:

| Dependency | Required Version |
|---|---|
| Python | 3.12 or 3.13 |
| Node.js | 20 or newer |
| npm | Included with Node.js |

### Installation (Windows)

Open PowerShell at the repository root and follow these steps.

**1. Create a Python virtual environment**

```powershell
python -m venv .venv
```

**2. Install backend dependencies**

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**3. Configure environment variables**

```powershell
Copy-Item .env.example .env
```

**4. Install frontend dependencies**

```powershell
npm.cmd ci --prefix frontend
```

---

## Running the Application

EdgeGen AI consists of a Python backend and a frontend development server. Start them in separate PowerShell terminals.

### Terminal 1: Backend

From the repository root, run:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### Terminal 2: Frontend

From the repository root, run:

```powershell
npm.cmd run dev --prefix frontend
```

Once both services are running, open the local frontend URL displayed in the terminal.

---

## Keyboard Accessibility

EdgeGen AI supports keyboard-based navigation.

- **Control + Shift + M:** Toggle the Tab key's focus-navigation behavior.
- **Escape, then Tab:** Move focus to the next interactive element.

---

## Project Information

**Repository:** [Full-Stack-EdgeGen-AI](https://github.com/nikhil8424/Full-Stack-EdgeGen-AI)

**Platform:** Local development environment

**Purpose:** Academic demonstration and reproducible functional testing.

