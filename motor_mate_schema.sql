-- Motor Mate | BIS 698 | Group 4 | Jack's Auto Repair
-- MySQL 8.0+ schema (also runs on MariaDB 10.5+). 8 tables, matching the project ERD.
--
-- The app runs this file automatically on start (CREATE TABLE IF NOT EXISTS),
-- so you normally don't need to run it yourself. To build the database by hand,
-- run the whole script in MySQL Workbench or the mysql command-line client.
--
-- On a server your professor gave you, the database usually already exists under
-- another name (for example bis698_group4). Then delete the CREATE DATABASE line
-- below and change USE motor_mate; to USE <your database name>;
--
-- Relationships
--   CUSTOMER 1 ─ * VEHICLE
--   VEHICLE 1 ─ * APPOINTMENT
--   ADMIN 1 ─ * APPOINTMENT              (decided_by_admin_id: who confirmed or declined it)
--   ADMIN 1 ─ * CUSTOMER                 (reset_handled_by: who issued a password-reset code)
--   SERVICE 1 ─ * APPOINTMENT            (the one service the customer asked for)
--   APPOINTMENT 1 ─ 0..1 REPAIR_JOB      (a job is opened when the owner confirms)
--   SERVICE 1 ─ * REPAIR_JOB             (the service performed on the job)
--   REPAIR_JOB 1 ─ * REQUIRED_PART
--   REPAIR_JOB 1 ─ 0..1 INVOICE

CREATE DATABASE IF NOT EXISTS motor_mate CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE motor_mate;

CREATE TABLE IF NOT EXISTS ADMIN (
    admin_id        INT           NOT NULL,
    username        VARCHAR(30)   NOT NULL,
    password_hash   VARCHAR(255)  NOT NULL,
    first_name      VARCHAR(80)   NOT NULL,
    last_name       VARCHAR(80)   NOT NULL,
    phone           VARCHAR(15)   NOT NULL DEFAULT '',
    email           VARCHAR(80)   NOT NULL DEFAULT '',
    PRIMARY KEY (admin_id),
    UNIQUE KEY uq_admin_username (username)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS CUSTOMER (
    customer_id         INT           NOT NULL,
    username            VARCHAR(30)   NOT NULL,
    password_hash       VARCHAR(255)  NOT NULL,
    first_name          VARCHAR(40)   NOT NULL,
    last_name           VARCHAR(40)   NOT NULL,
    phone               VARCHAR(15)   NOT NULL DEFAULT '',
    email               VARCHAR(80)   NOT NULL,
    street_address      VARCHAR(100)  NOT NULL DEFAULT '',
    city                VARCHAR(40)   NOT NULL DEFAULT '',
    postal_code         VARCHAR(10)   NOT NULL DEFAULT '',
    is_member           BOOLEAN       NOT NULL DEFAULT FALSE,
    member_since        DATE          NULL,
    reset_requested     BOOLEAN       NOT NULL DEFAULT FALSE,
    reset_request_date  DATETIME      NULL,
    reset_handled_by    INT           NULL,
    reset_code_hash     CHAR(64)      NULL,      -- SHA-256 of the one-time code (the code itself is never stored)
    reset_expires_at    DATETIME      NULL,
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customer_username (username),
    CONSTRAINT fk_customer_reset_admin FOREIGN KEY (reset_handled_by) REFERENCES ADMIN (admin_id),
    CONSTRAINT ck_customer_member CHECK (member_since IS NULL OR is_member = TRUE)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS VEHICLE (
    vehicle_id     INT          NOT NULL,
    customer_id    INT          NOT NULL,
    make           VARCHAR(30)  NOT NULL,
    model          VARCHAR(30)  NOT NULL,
    model_year     SMALLINT     NOT NULL,
    license_plate  VARCHAR(15)  NOT NULL,
    vin            VARCHAR(17)  NULL,
    color          VARCHAR(20)  NOT NULL DEFAULT '',
    PRIMARY KEY (vehicle_id),
    UNIQUE KEY uq_vehicle_plate (license_plate),
    UNIQUE KEY uq_vehicle_vin (vin),
    CONSTRAINT fk_vehicle_customer FOREIGN KEY (customer_id) REFERENCES CUSTOMER (customer_id),
    CONSTRAINT ck_vehicle_year CHECK (model_year BETWEEN 1980 AND 2100)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS SERVICE (
    service_id           INT           NOT NULL,
    service_name         VARCHAR(60)   NOT NULL,
    service_description  VARCHAR(200)  NOT NULL,
    standard_price       DECIMAL(8,2)  NOT NULL,
    is_active            BOOLEAN       NOT NULL DEFAULT TRUE,
    PRIMARY KEY (service_id),
    UNIQUE KEY uq_service_name (service_name),
    CONSTRAINT ck_service_price CHECK (standard_price > 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS APPOINTMENT (
    appointment_id       INT           NOT NULL,
    vehicle_id           INT           NOT NULL,
    service_id           INT           NOT NULL,                  -- the service the customer asked for
    requested_datetime   DATETIME      NOT NULL,
    scheduled_datetime   DATETIME      NULL,
    appointment_status   VARCHAR(15)   NOT NULL DEFAULT 'Pending',
    decided_by_admin_id  INT           NULL,
    created_date         DATETIME      NOT NULL,
    customer_notes       VARCHAR(255)  NOT NULL DEFAULT '',
    owner_message        VARCHAR(255)  NOT NULL DEFAULT '',   -- e.g. the reason a request was declined
    PRIMARY KEY (appointment_id),
    KEY ix_appointment_status (appointment_status),
    KEY ix_appointment_scheduled (scheduled_datetime),
    CONSTRAINT fk_appointment_vehicle FOREIGN KEY (vehicle_id) REFERENCES VEHICLE (vehicle_id),
    CONSTRAINT fk_appointment_service FOREIGN KEY (service_id) REFERENCES SERVICE (service_id),
    CONSTRAINT fk_appointment_admin   FOREIGN KEY (decided_by_admin_id) REFERENCES ADMIN (admin_id),
    CONSTRAINT ck_appointment_status  CHECK (appointment_status IN ('Pending', 'Confirmed', 'Completed', 'Cancelled')),
    CONSTRAINT ck_appointment_sched   CHECK (appointment_status <> 'Confirmed' OR scheduled_datetime IS NOT NULL)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS REPAIR_JOB (
    job_id                INT           NOT NULL,
    appointment_id        INT           NOT NULL,
    service_id            INT           NOT NULL,                 -- the service performed
    repair_status         VARCHAR(25)   NOT NULL DEFAULT 'Pending',
    inspection_notes      VARCHAR(500)  NOT NULL DEFAULT '',
    date_received         DATETIME      NULL,
    estimated_completion  DATE          NOT NULL,
    date_completed        DATETIME      NULL,
    completion_note       VARCHAR(300)  NOT NULL DEFAULT '',   -- shown in History once the job is completed
    PRIMARY KEY (job_id),
    UNIQUE KEY uq_job_appointment (appointment_id),             -- one repair job per appointment
    KEY ix_job_status (repair_status),
    CONSTRAINT fk_job_appointment FOREIGN KEY (appointment_id) REFERENCES APPOINTMENT (appointment_id),
    CONSTRAINT fk_job_service     FOREIGN KEY (service_id)     REFERENCES SERVICE (service_id),
    CONSTRAINT ck_job_status CHECK (repair_status IN ('Pending', 'In Progress', 'Awaiting Parts', 'Ready for Pickup', 'Completed')),
    CONSTRAINT ck_job_completed CHECK (repair_status <> 'Completed' OR (date_completed IS NOT NULL AND CHAR_LENGTH(completion_note) >= 10))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS REQUIRED_PART (
    part_id         INT           NOT NULL,
    job_id          INT           NOT NULL,
    part_name       VARCHAR(80)   NOT NULL,
    quantity        SMALLINT      NOT NULL DEFAULT 1,
    unit_price      DECIMAL(8,2)  NOT NULL DEFAULT 0,
    part_status     VARCHAR(20)   NOT NULL DEFAULT 'Requested',
    date_requested  DATE          NOT NULL,
    date_received   DATE          NULL,
    PRIMARY KEY (part_id),
    UNIQUE KEY uq_part_per_job (job_id, part_name),
    CONSTRAINT fk_part_job FOREIGN KEY (job_id) REFERENCES REPAIR_JOB (job_id) ON DELETE CASCADE,
    CONSTRAINT ck_part_amounts  CHECK (quantity > 0 AND unit_price >= 0),
    CONSTRAINT ck_part_status   CHECK (part_status IN ('Requested', 'Ordered', 'Received')),
    CONSTRAINT ck_part_received CHECK (part_status <> 'Received' OR date_received IS NOT NULL)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS INVOICE (
    invoice_id       INT           NOT NULL,
    job_id           INT           NOT NULL,
    service_charge   DECIMAL(8,2)  NOT NULL,
    parts_charge     DECIMAL(8,2)  NOT NULL DEFAULT 0,
    invoice_date     DATETIME      NOT NULL,
    subtotal_amount  DECIMAL(8,2)  NOT NULL,
    discount_amount  DECIMAL(8,2)  NOT NULL DEFAULT 0,
    tax_amount       DECIMAL(8,2)  NOT NULL DEFAULT 0,
    total_amount     DECIMAL(8,2)  NOT NULL,
    payment_status   VARCHAR(15)   NOT NULL DEFAULT 'Unpaid',
    PRIMARY KEY (invoice_id),
    UNIQUE KEY uq_invoice_job (job_id),                          -- one invoice per repair job
    CONSTRAINT fk_invoice_job FOREIGN KEY (job_id) REFERENCES REPAIR_JOB (job_id),
    CONSTRAINT ck_invoice_payment  CHECK (payment_status IN ('Unpaid', 'Paid')),
    -- The stored totals can never disagree with the charges:
    CONSTRAINT ck_invoice_subtotal CHECK (subtotal_amount = service_charge + parts_charge),
    CONSTRAINT ck_invoice_total    CHECK (total_amount = subtotal_amount - discount_amount + tax_amount),
    CONSTRAINT ck_invoice_amounts  CHECK (service_charge >= 0 AND parts_charge >= 0 AND tax_amount >= 0
                                          AND discount_amount >= 0 AND discount_amount <= subtotal_amount)
) ENGINE=InnoDB;
