# MoMo Sim – Simulated Mobile Money App with a Jenkins CI Pipeline

**Group 2 – CEF431: Software Quality: Tools and Methods**

A small mobile money web application (Flask + SQLite) used as the project under test for
our Jenkins Continuous Integration pipeline.

> **Simulation only.** No real money is moved and no payment provider (MTN MoMo, Orange
> Money, banks) is connected. Accounts, balances and transactions are stored in a local
> SQLite database. Use test data only.

## Features

| Feature | Rules |
|---|---|
| Register | Name 2–50 letters; Cameroon mobile number (9 digits starting with 6, optional +237); 4-digit PIN, not all the same digit, entered twice; no duplicate numbers |
| Log in | Phone + PIN. After **3 wrong PINs** the account is **locked** |
| Deposit (cash in) | 100 – 500,000 FCFA per deposit, no fee |
| Send money (2 steps) | 1) recipient + amount → 2) review fee and total → confirm with PIN. 100 – 500,000 FCFA per transfer; daily limit 1,000,000 FCFA; cannot send to yourself; balance must cover amount + fee |
| History | All deposits, sent and received transfers, with fees |

### Transfer fee schedule (fictional)

| Amount (FCFA) | Fee |
|---|---|
| 100 – 1,000 | Free |
| 1,001 – 5,000 | 50 |
| 5,001 – 25,000 | 150 |
| 25,001 – 100,000 | 1% of the amount, rounded up |
| 100,001 – 500,000 | 1,500 |

## Project structure

```
app/
  __init__.py      app factory
  fees.py          fee schedule and limits (pure functions)
  validators.py    phone, PIN, name and amount validation
  services.py      business logic: accounts, login/locking, deposits, transfers, history
  routes.py        web pages
  db.py, schema.sql
  templates/       HTML pages
tests/
  test_fees.py         unit tests        (@pytest.mark.unit)
  test_validators.py   unit tests        (@pytest.mark.unit)
  test_services.py     integration tests (@pytest.mark.integration) – real SQLite database
  test_web.py          system tests      (@pytest.mark.system) – full user journeys
Jenkinsfile        CI pipeline
```

**96 automated tests**: 61 unit, 24 integration, 11 system. Branch coverage ≈ 94%.

## Run it on your computer

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

python run.py                     # open http://127.0.0.1:5000
pytest -v                         # run all tests
pytest -m unit                    # only one level: unit / integration / system
pytest --cov=app --cov-branch --cov-report=term-missing   # with coverage
flake8                            # static analysis
```

## The Jenkins pipeline

| Stage | What it does | Fails the build when |
|---|---|---|
| Checkout | Fetches the latest commit from GitHub | – |
| Set up Python | Creates a virtual environment and installs requirements | install fails |
| Static Analysis (flake8) | Checks code style and common errors without running the code | any flake8 warning |
| Unit Tests | Fee schedule and validators | any test fails |
| Integration Tests | Services with a real SQLite database | any test fails |
| System Tests | Full journeys through the web pages | any test fails |
| Coverage Gate | Combined branch coverage report | coverage < 85% |

Test results (JUnit XML), the flake8 report and the HTML coverage report are published
on every build, including failed ones. Jenkins polls GitHub every 5 minutes.

### Push to GitHub

Create an empty repository (e.g. `La-FET/group2-momo-sim`), then from this folder:

```bash
git init
git add .
git commit -m "Initial commit: MoMo Sim app, tests and Jenkinsfile"
git branch -M main
git remote add origin https://github.com/La-FET/group2-momo-sim.git
git push -u origin main
```

### Create the Jenkins job

1. **New Item** → name `MoMoSimCI` → **Pipeline** → OK
2. Pipeline → Definition: **Pipeline script from SCM** → SCM: **Git**
3. Repository URL: your repo URL · Branch: `*/main` · Script Path: `Jenkinsfile` → **Save**
4. Click **Build Now** once (this also activates the polling trigger)

## CI demonstration (screenshots for the report)

| Step | What to do | Expected |
|---|---|---|
| 1. Green build | Build Now | All 7 stages green, 96 tests passed |
| 2. Inject a defect | In `app/fees.py` change `(5_000, 50),` to `(4_999, 50),` then commit and push | Build starts automatically and **fails** at Unit Tests: `test_transfer_fee_at_band_boundaries[5000-50]` fails (5,000 FCFA is now charged 150 instead of 50) |
| 3. Fix | Change it back to `(5_000, 50),`, commit and push | Build returns to green |

Optional extra demo: add an unused import (e.g. `import os`) to any file and push – the
build fails at **Static Analysis** before any test runs.
