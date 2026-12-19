# Smart Live Bus Tracking (academic prototype, simulated data)
Needs Python 3.11+ and Node.js 20.19+ or 22.12+. Open this folder in VS Code and use two terminals.

Terminal 1:
    cd backend
    python -m venv .venv
    .venv\Scripts\activate        (Linux/Mac: source .venv/bin/activate)
    pip install -r requirements.txt
    copy .env.example .env         (Linux/Mac: cp)
    (put a SECRET_KEY in .env: python -c "import secrets;print(secrets.token_hex(32))")
    alembic upgrade head
    python setup_demo.py          (creates the portal accounts and demo data)
    uvicorn main:app --reload

Terminal 2:
    cd frontend
    npm install
    npm run dev

Open http://localhost:5173 (API docs: http://127.0.0.1:8000/docs)

Portals: /passenger, /driver, /admin. Coordinates, stops and distances are approximate demo values.
Test: cd backend, then python test_app.py

Set `DEMO_ADMIN_PASSWORD`, `DEMO_DRIVER1_PASSWORD`, `DEMO_DRIVER2_PASSWORD`, and
`DEMO_PASSENGER_PASSWORD` in `backend/.env` before running `setup_demo.py`.
For one-click demo sign-in, set the corresponding `VITE_DEMO_*_PASSWORD`
variables in `frontend/.env.local` to the same values. These local files are
ignored by Git; do not use demo passwords with real data or expose them publicly.

## Phone GPS (driver)
Use strong account passwords before running `npm run phone` instead of `npm run dev`. On a phone on the same Wi-Fi, open the "Network" https address it prints, accept the certificate warning (self-signed), log in as driver and tap Share phone GPS.
Allow Node.js through Windows Firewall if asked. The fix is used only within 3 km of the route; away from it, the simulation continues. Indoors, demo with simulation.

## Crowd and editing
Crowd level is what staff report (expires after 30 minutes). In Admin, end a trip before editing its route or deleting its bus or route.

## Supabase
Create a project, click Connect, copy the Session pooler string into DATABASE_URL, starting it with postgresql+psycopg2://
Run alembic upgrade head to create the st_* tables (row level security is enabled on them).
Rollback: alembic downgrade 0001 removes accounts. Never run downgrade base on real data: it deletes every table.

## Demo steps (use one browser tab per portal)
1. Passenger: watch the buses. 2. Driver1: send a tyre puncture. 3. Admin: approve. 4. Passenger: delay and new ETA appear. 5. Admin: resolve.
When a bus arrives, restart its trip from Admin.

## How it works
Positions are computed from trip start time, speed and approved delays (simulation; phone GPS optional). Time runs 10x faster (TIME_SCALE=1 for real time),
so arrival clock times are in "bus time". The Random Forest is trained on synthetic data. Points A/B and coordinates are approximate: add your own route in Admin.
The map draws straight lines between stops and needs internet.

## Upgrading from an earlier version
Run `alembic upgrade head` (adds operator, bus status, trip status, incident location, GPS history, stop log).
Route stop lines may carry optional speed (km/h) and stop minutes: `Mandya,45,12.52,76.89,50,3`.
The driver portal starts, completes and cancels trips; admin has GPS monitoring, Stops and Platforms pages.

## AI arrival prediction
Passenger "AI predictions" and admin "AI / ML lab" pages explain the model, compare algorithms and let you try predictions.
The trained model is included. `python train_model.py` rebuilds the dataset and retrains (about 10 seconds); it also runs automatically
if your scikit-learn version differs. Details: docs/PROJECT.md. After updating, run `alembic upgrade head`.
