# NutriCare AI Backend Test Suite

Automated API tests for the NutriCare AI FastAPI backend using `pytest` and FastAPI `TestClient`.

## Database Isolation

- All tests run against an **ephemeral in-memory SQLite database** (`sqlite:///:memory:`) created fresh for each test function and dropped on teardown.
- FastAPI's `get_db` dependency is overridden via `app.dependency_overrides[get_db]` in [`conftest.py`](conftest.py).
- **Production Supabase PostgreSQL records are never read, modified, or deleted.**

## Running the Tests

From the `backend/` directory, run `pytest` using the virtual environment:

```powershell
cd C:\Mini_project\Nutricare\backend
.\venv\Scripts\python.exe -m pytest -v
```

### Generate a Test Report (JUnit XML)

```powershell
cd C:\Mini_project\Nutricare\backend
.\venv\Scripts\python.exe -m pytest -v --junitxml=tests/report.xml
```

### Run a Specific Test Class or Test Case

```powershell
.\venv\Scripts\python.exe -m pytest -v -k "TestCreateDietSurvey"
.\venv\Scripts\python.exe -m pytest -v -k "TestGetDietSurvey"
.\venv\Scripts\python.exe -m pytest -v -k "TestUpdateDietSurvey"
```
