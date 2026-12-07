# Motor Mate

BIS 698 · Group 4 · Jack’s Auto Repair, Mount Pleasant, Michigan

Python + Streamlit front end, **MySQL** database.
![Motor Mate ERD](Motor_Mate_ERD.png)

## 1. Set up MySQL (once)

1. Install **MySQL Community Server 8** (Windows: *MySQL Installer* → "Server only" or "Developer Default", which also installs MySQL Workbench). Remember the **root password** you choose.
2. Make sure the server is running. In Windows, check the *Services* app for **MySQL80**, or open MySQL Workbench and connect.
3. Open **config.py** and enter your MySQL password:

```python
MYSQL = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "your-password-here",
    "database": "motor_mate",
}
```

That's all. On first start, Motor Mate creates the `motor_mate` database and its 11 tables, then adds the sample data. If you prefer, you can build the database yourself first by running `database/motor_mate_schema.sql` in MySQL Workbench.

To use a separate MySQL user instead of root, create it in Workbench and give it rights on `motor_mate`:

```sql
CREATE USER 'motormate'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON motor_mate.* TO 'motormate'@'localhost';
```

### Using a remote / hosted MySQL server

To use a server other than your own computer (one your professor provides, or a cloud host such as AWS RDS, Azure, Google Cloud SQL or Aiven), copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in its details:

```toml
[mysql]
host = "the server name or IP address"
port = 3306
user = "your username"
password = "your password"
database = "the database (schema) name"
ssl_mode = "required"     # disabled | preferred | required | verify_ca | verify_identity
ssl_ca = ""               # path to the provider's CA certificate (.pem), needed for verify_ca / verify_identity
```

These values override `config.py`, and the password stays out of the code. Keep `secrets.toml` private. Environment variables (`MM_DB_HOST`, `MM_DB_PORT`, `MM_DB_USER`, `MM_DB_PASSWORD`, `MM_DB_NAME`, `MM_DB_SSL_MODE`, `MM_DB_SSL_CA`, `MM_DB_CONNECT_TIMEOUT`) override both. You can also put the same keys into `MYSQL` in `config.py`.

Hosted servers usually only accept connections from listed IP addresses. Add your computer's public IP address to the server's firewall or "authorized networks" list.

Then run `.\.venv\Scripts\python.exe test_connection.py`, or `py test_connection.py`. It tells you whether it can reach the server and open the database, and what permissions you have. The app creates its tables in that database on first start. Your account needs CREATE, ALTER, INDEX, REFERENCES, SELECT, INSERT, UPDATE and DELETE on it. Creating databases is not needed.

## 2. Run the app on Windows

Double-click **Start_Motor_Mate.cmd** inside the motor_mate folder (Python 3.10 or newer is required). The first launch installs the Python packages, including `mysql-connector-python`. Keep the command window open while you use the site, and press Ctrl+C in it to stop.

To start manually, open PowerShell in this folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If the app can't reach MySQL, it shows a page saying what went wrong (server not running, wrong password and so on).

## 2b. Windows program (.exe) for people without Python

Build it once on any Windows PC that has Python 3.10 or newer: double-click **build_exe.cmd**. It takes a few minutes and produces:

- `dist\Motor Mate\`: the program folder. Double-click **Motor Mate.exe**.
- `Motor_Mate_Windows.zip`: the same folder zipped, ready to share. The people you share it with don't need Python.

The program opens the app in the browser at http://localhost:8501, just like Start_Motor_Mate.cmd. **config.py** is copied next to Motor Mate.exe and is not built into the program, so the MySQL settings can be changed with Notepad. Note that anyone with the zip can read the database password in it. HOW_TO_RUN.txt in the folder explains the rest to users.

The build recipe is in `packaging/` (`motor_mate.spec` for PyInstaller, `run_motor_mate.py` as the launcher). A .exe can only be built on Windows. On a Mac the same recipe builds a Mac program.

## 3. The database

8 tables, matching the project ERD (`database/Motor_Mate_ERD.png` / `.pdf`). `database/Motor_Mate_ERD_changes.png` highlights the columns added to the original ERD.

| Table | Holds |
| --- | --- |
| `ADMIN` | Shop-owner login and contact details (password stored as plain text in `password_hash`) |
| `CUSTOMER` | Customer accounts, loyalty membership, password-reset requests |
| `VEHICLE` | Vehicles, each owned by one customer |
| `SERVICE` | Services and standard prices |
| `APPOINTMENT` | One service request: vehicle, requested service, requested and scheduled time, status, the owner's decision and message |
| `REPAIR_JOB` | One job per confirmed appointment: the service performed, status, notes, dates, completion note |
| `REQUIRED_PART` | Parts required for each job, with price and status |
| `INVOICE` | One invoice per job: charges, subtotal, discount, tax, total, payment status |

These columns were added to the original ERD because the app needs them:
- `APPOINTMENT.service_id`: the service requested, one per request
- `APPOINTMENT.owner_message`: the reason a request was declined
- `REPAIR_JOB.completion_note`: shown in History
- `REQUIRED_PART.unit_price`: used for the parts charge
- `CUSTOMER.reset_code_hash` and `CUSTOMER.reset_expires_at`: the one-time password-reset code

Keys are `INT`. The app shows them with a prefix, e.g. customer 72 appears as CUS-0072.

Primary keys, foreign keys, unique keys and CHECK constraints enforce the rules in the database itself:

- `total_amount = subtotal_amount - discount_amount + tax_amount`
- a completed job needs a completion note
- a confirmed appointment needs a scheduled time
- statuses must be one of the allowed values
- prices and quantities must be positive
- plates and usernames must be unique

`database/review_queries.sql` has ready-made JOIN queries to show in MySQL Workbench.

Every save is one transaction. If two people edit the same record at the same time, the second save is stopped with a message instead of overwriting the first.

A `motor_mate` database created by an earlier release, with a different table layout, is replaced automatically on the next start. It only ever held sample data.

## 4. Try the workflow

| Demo role | Username | Password |
| --- | --- | --- |
| Customer | alexjohnson | motormate1 |
| Shop owner | admin | garage123 |

1. **Book (customer).** Choose Book, then pick a vehicle, a service, a date and one of the open times. Invalid or missing entries are listed in one message. Cancel returns to My Garage.
2. **Decide (owner).** In Appointments (status tabs with counts, search, date filter), review a request and confirm an open time, or decline it with a message for the customer.
3. **Work the job (owner).** Confirming opens a repair job (*Pending*). In Repair Jobs & Parts, update the status, notes and estimated ready date.
4. **Parts (owner).** **Parts required for this job** lists each part with its price and status. Its dropdown adds a part from the parts list or updates a part's status. The job moves to *Awaiting Parts* while any part is outstanding.
5. **Track (customer).** My Garage shows one status per repair: Pending, In Progress, Awaiting Parts or Ready for Pickup.
6. **Finish and bill (owner).** Choose Completed and write a completion note. The job moves to History. Jobs that are Ready for Pickup or Completed can be invoiced, and invoices download as PDF.
7. **Passwords.** Sign in → *Forgot password?* opens the Reset Password page, where the customer requests a code.
   - The owner sees the request on the Overview page and under **Password Resets** in the sidebar, which shows the number waiting.
   - The owner checks the customer's details, ticks "I confirmed this is…", then issues a one-time code. The code is valid for 30 minutes and is shown once.
   - The customer enters the code on the same Reset Password page.
   - Signed-in customers use Profile & security → *Change password*.

Other sample customers use the same demo password (motormate1); see the sample data in `data.py`. To start over with fresh sample data, run `DROP DATABASE motor_mate;` in Workbench and restart the app.

## Customer layout

Signed-in customers get their own account as the home page (My Garage). It shows:
- what needs their attention: unpaid invoices, vehicles ready for pickup, requests waiting or declined, and parts on order
- upcoming visits and repairs in the shop
- their vehicles, loyalty status and invoices

Navigation is a wide sidebar on the left, with counts for pending appointments, unpaid invoices and vehicles ready for pickup. On a phone the sidebar is replaced by a Menu dropdown at the top. Visitors who aren't signed in see the public home page with the top menu.

## Analytics (owner)

**Analytics** in the owner sidebar has filters for period, service and customer type, and six tabs:

- **Overview:** revenue billed, collected and outstanding, average invoice, appointments, cancellation rate, repairs completed, average days in the shop, and active jobs.
- **Revenue:** revenue by service, labor vs parts by month, loyalty members vs other customers, and unpaid invoices by age.
- **Appointments:** appointments per week, by status, by weekday and by hour, booking lead time, and requests by service.
- **Repairs & parts:** average days in the shop by service, repairs completed per month, top parts by spend, and parts not received yet.
- **Customers:** customers served, repeat rate, loyalty share, and top customers by revenue.
- **Monthly report:** a month-by-month table with CSV downloads.

Every card and table row is clickable and opens the records behind it. Every chart has a *Show as table* option.

So the charts have something to show, the sample data includes about six months of finished visits for 12 more customers (IDs CUS-0101…, APT-0501…). A database created by an earlier release gets this history added once, on the next start. Nothing existing is changed.

## Tables and lists

Every list row is clickable and highlights when you point at it, so there are no separate View/Open/Edit buttons. Long lists show 15 rows with a *Show more* button. Filter dropdowns sit above the lists.

## Settings

Shop hours, slot length, service bays and the other booking rules are in **config.py** (placeholders to confirm with Jack). Set `PREVIEW_MODE = True` there for a screen walkthrough that doesn't need MySQL and saves nothing.
