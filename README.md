# SmartHomeHub — IoT Device Management Database

A relational database and menu-driven application for managing smart-home IoT devices: customers, hubs, devices, sensor readings, events, automation rules and service-plan subscriptions.

Built as a semester project for **CS 631 – Data Management Systems Design** at NJIT, covering the full database development lifecycle: conceptual design (EER), logical design (relational schema) and implementation (SQL + Python).

---

## Features

- **14-table relational schema** with primary, secondary and foreign keys, `CHECK` constraints and cascading deletes
- **Menu-driven Python application** with four modules:
  - **Device & Event Management** — query, add, update and remove devices; device status (online/offline, category, hub); events per device
  - **Rule & Automation Management** — query, add, update and remove automation rules; manage their triggers and actions; rules per customer
  - **Customer & Subscription Management** — query, add, update and remove customers; customer status; manage hub subscriptions to service plans
  - **Reporting** — five analytical reports (below)
- **Report charts** — every report can be displayed as a bar chart (matplotlib)
- **Synthetic data generator** — reproducible, referentially consistent sample data (~3,200 rows)
- **Custom SQL console** — run any SQL statement against the database from the app
- **Integrity enforcement** — database constraints plus application-level checks for rules a schema cannot express

## Reports

| # | Report | SQL techniques |
|---|---|---|
| 1 | Total events per device category per month | `JOIN`, `strftime`, `GROUP BY` |
| 2 | Average number of readings per device (overall and by category) | `LEFT JOIN`, nested aggregation |
| 3 | Top 10 devices generating the most events | `GROUP BY`, `ORDER BY … DESC`, `LIMIT` |
| 4 | Customers with the highest monthly cost | multi-table `JOIN`, `SUM` |
| 5 | Number of automation rules per customer | chained `LEFT JOIN`, `COUNT` |

## Data model

```mermaid
erDiagram
    CUSTOMER ||--|{ HUB : has
    PLAN ||--o{ HUB : "subscribed by"
    HUB ||--o{ DEVICE : manages
    HUB ||--o{ RULE : administers
    DEVICE ||--o{ READING : produces
    DEVICE ||--o{ EVENT : generates
    DEVICE ||--o| S_CAMERA : "is a"
    DEVICE ||--o| S_LOCK : "is a"
    DEVICE ||--o| THERMOSTAT : "is a"
    DEVICE ||--o{ ACTION : "targeted by"
    DEVICE |o--o{ TRIGGER : informs
    RULE ||--|{ EXECUTES : ""
    ACTION ||--|{ EXECUTES : ""
    RULE ||--|{ IS_ACTIVATED_BY : ""
    TRIGGER ||--|{ IS_ACTIVATED_BY : ""
```

**Design highlights**

- **Weak entities** — `READING` and `EVENT` are keyed by `(DID, ReadID)` / `(DID, EID)` and are deleted with their device (`ON DELETE CASCADE`).
- **Specialization** — `DEVICE` is specialized (disjoint, partial) into `S_CAMERA`, `S_LOCK` and `THERMOSTAT`, mapped to one table per subclass.
- **Many-to-many** — rules and actions (`EXECUTES`) and rules and triggers (`IS_ACTIVATED_BY`) are linked through junction tables, so one action or trigger can be shared by several rules.
- **Constraints** — e.g. `CHECK (MinTemp < MaxTemp)`, `BatteryLevel BETWEEN 0 AND 100`, `Cost >= 0`, unique customer email and plan name.

## Tech stack

Python 3 · SQLite (`sqlite3`) · matplotlib

## Getting started

```bash
git clone https://github.com/desaivedika/smartHomehub-database.git
cd smartHomehub-database
pip install matplotlib        # for report charts
python setup_db.py            # build smarthomehub.db from schema.sql + data.sql
python app.py                 # start the application
```

Optional: regenerate the sample data with `python generate_data.py` before running `setup_db.py`.

## Repository structure

| File | Purpose |
|---|---|
| `schema.sql` | Creates the 14 tables (keys, foreign keys, constraints) |
| `data.sql` | Sample data as `INSERT` statements |
| `generate_data.py` | Generates `data.sql` (fixed seed, parent-first insertion order) |
| `setup_db.py` | Builds `smarthomehub.db` and checks referential integrity |
| `reports.sql` | The five report queries |
| `app.py` | Menu-driven application |
| `demo_queries.sql` | Example queries, constraint tests and a cascade demo |
| `smarthomehub.db` | Pre-built SQLite database |

## Sample data

12 customers · 3 service plans · 15 hubs · 103 devices (18 cameras, 11 locks, 9 thermostats) · 891 readings · 1,936 events (July–December 2026) · 37 automation rules with 45 actions and 39 triggers. All data is synthetic.

## Author

**Vedika Desai** — M.S. Data Science, New Jersey Institute of Technology
