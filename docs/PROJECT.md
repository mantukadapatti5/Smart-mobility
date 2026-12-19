# Project documentation

## Architecture
```mermaid
flowchart LR
  B[Browser: React, Router, Axios, Leaflet, Recharts] -->|REST and WebSocket| A[FastAPI]
  A --> D[(SQLite or Supabase PostgreSQL)]
  A --> M[Random Forest, synthetic data]
  P[Driver phone GPS] --> A
```

## Database (logical relationships; no foreign key constraints yet)
```mermaid
erDiagram
  ST_BUSES ||--o{ ST_TRIPS : runs
  ST_ROUTES ||--o{ ST_TRIPS : follows
  ST_BUSES ||--o{ ST_SCHEDULES : planned
  ST_ROUTES ||--o{ ST_SCHEDULES : planned
  ST_SCHEDULES ||--o{ ST_RUNS : records
  ST_TRIPS ||--o| ST_RUNS : timing
  ST_TRIPS ||--o{ ST_INCIDENTS : has
  ST_TRIPS ||--o| ST_GPS : latest
  ST_TRIPS ||--o| ST_CROWD : latest
  ST_USERS ||--o{ ST_BUSES : drives
  ST_TRIPS ||--o{ ST_GPSLOG : history
  ST_TRIPS ||--o{ ST_STOPLOG : stops_passed
  ST_TRIPS ||--o{ ST_PREDLOG : predictions
```

## Pages
AI pages: /passenger/ai and /admin/ml.
Portals: /passenger (live, bus/:id, timetable, profile), /driver (my trip, profile), /admin (dashboard, incidents, trips, buses, routes, timetable, reports, gps, stops, platforms, users, profile).

## Machine learning: how arrival times are predicted
**Problem.** Given where a bus is now, predict the minutes until each later stop.
**Dataset.** `backend/ml/engine.py` creates 30,000 synthetic situations (`backend/ml/artifacts/dataset.csv`). The true time comes from the rules in `backend/ml/world.py`:
rush-hour traffic (up to 38% slower, less on weekends), city roads at 60% speed (first 8 km and last 12 km of a route), rain, time stopped at stops, noise and random small delays.
The bus simulator uses the same rules, so the portal's buses behave like the training world. The data is synthetic, so accuracy shows the method works, not how real KSRTC roads behave.
**Features (9).** remaining_km, city_km, stops_left, dwell_total_min, hour, day_of_week, weather, nominal_speed, current_speed.
**Algorithms compared.** Linear regression, random forest, gradient boosting, histogram gradient boosting (all regression, because the target is a number of minutes).
**Evaluation.** 70% train, 15% validation (choose the model), 15% test (final scores: MAE, RMSE, R²). Two simple estimates are scored too: current-speed extrapolation and timetable speed.
**Using it.** `backend/main.py` calls `ai.predict` for every later stop of every running bus, and adds the minutes left of any admin-approved delay. This feeds the passenger ETA table, expected arrival and on-time status, alternative bus suggestions, the timetable's AI journey time and the driver page.
**Live validation.** The first prediction for each stop is saved and compared with the time the bus really passed (`/api/ml/live`).
**Retraining.** `python train_model.py` or the admin button (AI / ML lab). Real recorded journeys can be added to the CSV with the same columns.

## API (request details at /docs)
- POST /api/register
- POST /api/login
- POST /api/logout
- POST /api/password
- GET /api/users
- POST /api/users
- PATCH /api/users/{uid}
- GET /api/state
- GET /api/admin
- POST /api/incidents
- PATCH /api/incidents/{iid}
- POST /api/buses
- POST /api/routes
- GET /api/routes
- POST /api/trips
- GET /api/driver/me
- POST /api/driver/start
- POST /api/trips/{tid}/status
- GET /api/gps/{tid}/history
- POST /api/gps
- POST /api/crowd
- DELETE /api/trips/{tid}
- PUT /api/buses/{bid}
- DELETE /api/buses/{bid}
- PUT /api/routes/{rid}
- DELETE /api/routes/{rid}
- GET /api/timetable
- PUT /api/schedules/{sid}
- DELETE /api/schedules/{sid}
- POST /api/schedules
- POST /api/schedules/{sid}/start
- GET /api/reports
- GET /api/alternatives/{tid}
- GET /api/ml/info
- GET /api/ml/predict
- GET /api/ml/live
- POST /api/ml/retrain
- WS /ws

## Test results (backend/test_app.py)
- ALL TESTS PASSED {'mae': 3.67, 'rmse': 5.9, 'r2': 0.989, 'baseline_mae': 12.73, 'model': 'Hist gradient boosting', 'data': 'synthetic'}
- NEW FEATURE TESTS PASSED
- TIMETABLE TESTS PASSED
- ACCOUNT AND MIGRATION TESTS PASSED
- PASSWORD TEST PASSED
- ALTERNATIVES TEST PASSED
- SEPARATE PORTAL LOGIN TEST PASSED
- FULL FEATURE TESTS PASSED
- ML TESTS PASSED Hist gradient boosting 3.67

## Files
- ./README.md
- ./backend/.env.example
- ./backend/alembic.ini
- ./backend/create_admin.py
- ./backend/main.py
- ./backend/migrations/README
- ./backend/migrations/env.py
- ./backend/migrations/script.py.mako
- ./backend/migrations/versions/0001_baseline.py
- ./backend/migrations/versions/0002_users.py
- ./backend/migrations/versions/0003_operations.py
- ./backend/migrations/versions/0004_predictions.py
- ./backend/ml/__init__.py
- ./backend/ml/artifacts/dataset.csv
- ./backend/ml/artifacts/meta.json
- ./backend/ml/artifacts/model.joblib
- ./backend/ml/engine.py
- ./backend/ml/world.py
- ./backend/requirements.txt
- ./backend/setup_demo.py
- ./backend/test_app.py
- ./backend/train_model.py
- ./docs/PROJECT.md
- ./frontend/dist/assets/index-BpEX91Zu.css
- ./frontend/dist/assets/index-CrVTakoG.js
- ./frontend/dist/index.html
- ./frontend/index.html
- ./frontend/package-lock.json
- ./frontend/package.json
- ./frontend/src/AI.tsx
- ./frontend/src/Admin2.tsx
- ./frontend/src/Alternatives.tsx
- ./frontend/src/App.tsx
- ./frontend/src/Driver.tsx
- ./frontend/src/Schedule.tsx
- ./frontend/src/api.ts
- ./frontend/src/index.css
- ./frontend/src/pages.jsx
- ./frontend/vite.config.js
