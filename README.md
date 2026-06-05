# Crime Management System — Full Stack

## Project Structure

```
crime_management/
├── app.py              ← Flask REST API (connects to your backend logic)
├── run.sh              ← One-click startup script
├── templates/
│   └── index.html      ← Full frontend (dark tactical UI)
└── README.md
```

## Setup & Run

### 1. Install dependencies
```bash
pip install flask flask-cors mysql-connector-python
```

### 2. Start Flask server
```bash
python app.py
# OR
bash run.sh
```

### 3. Open in browser
```
http://localhost:5000
```

### 4. Enter MySQL credentials
Enter your MySQL host, username, and password in the login screen.
The app will automatically:
- Create the `crime` database
- Create all 10 tables
- Set up 3 Views, 1 Stored Procedure, 2 Triggers
- Seed 6 sample records per table

---

## Features (All 12 Modules Covered)

| Module | Feature | UI Location |
|--------|---------|-------------|
| 1 | View all records | Sidebar → Records |
| 2 | Insert records | Add Records |
| 3 | Update records | Update |
| 4 | Delete records | Table row buttons |
| 5 | ALTER TABLE | (via API — triggered on schema changes) |
| 6 | JOIN Queries | Analytics → JOIN Queries |
| 7 | Aggregates | Analytics → Aggregates |
| 8 | Views | Crimes / FIR / Suspects pages |
| 9 | Stored Procedure | Operations → File FIR |
| 10 | Schema / Keys | Schema → Keys & Schema |
| 11 | Triggers | Schema → Triggers |
| 12 | Subqueries + Search | Analytics → Subqueries + Search |

## API Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| POST | /api/config | Connect to MySQL |
| GET | /api/dashboard | Stats for dashboard |
| GET/POST | /api/users | List / Add users |
| GET/POST | /api/crimes | Crime list / Report crime |
| PUT | /api/crimes/:id/status | Update crime status |
| POST | /api/fir/file | File FIR (stored procedure) |
| GET | /api/joins/:n | Join query 1–6 |
| GET | /api/aggregates/:n | Aggregate query 1–7 |
| GET | /api/subqueries/:n | Subquery 1–3 |
| GET | /api/search?q= | Keyword search |
| GET | /api/schema/pk | Primary keys |
| GET | /api/schema/fk | Foreign keys |
| GET | /api/schema/triggers | Trigger list |
