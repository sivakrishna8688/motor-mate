-- Motor Mate | BIS 698 | Group 4
-- Review queries for the Motor Mate MySQL database (8 tables, see motor_mate_schema.sql).
-- Run them one at a time in MySQL Workbench (or the mysql client) to see each result grid.
-- Change the USE line if your database has another name.

USE motor_mate;

-- 1. Appointment queue with the service each customer asked for.
--    Pending first, loyalty members first, then by requested time.
SELECT a.appointment_id, CONCAT(c.first_name, ' ', c.last_name) AS customer, c.is_member,
       CONCAT(v.make, ' ', v.model) AS vehicle, s.service_name AS requested_service,
       a.requested_datetime, a.scheduled_datetime, a.appointment_status
FROM APPOINTMENT a
JOIN VEHICLE  v ON v.vehicle_id  = a.vehicle_id
JOIN CUSTOMER c ON c.customer_id = v.customer_id
JOIN SERVICE  s ON s.service_id  = a.service_id
ORDER BY (a.appointment_status = 'Pending') DESC, c.is_member DESC, a.requested_datetime;

-- 2. Active repair jobs (everything not Completed) with their parts status.
SELECT j.job_id, CONCAT(c.first_name, ' ', c.last_name) AS customer,
       CONCAT(v.model_year, ' ', v.make, ' ', v.model) AS vehicle, j.repair_status, j.estimated_completion,
       COUNT(p.part_id) AS parts, COALESCE(SUM(p.part_status <> 'Received'), 0) AS parts_not_received
FROM REPAIR_JOB j
JOIN APPOINTMENT a ON a.appointment_id = j.appointment_id
JOIN VEHICLE     v ON v.vehicle_id     = a.vehicle_id
JOIN CUSTOMER    c ON c.customer_id    = v.customer_id
LEFT JOIN REQUIRED_PART p ON p.job_id  = j.job_id
WHERE j.repair_status <> 'Completed'
GROUP BY j.job_id, customer, vehicle, j.repair_status, j.estimated_completion
ORDER BY FIELD(j.repair_status, 'Pending', 'In Progress', 'Awaiting Parts', 'Ready for Pickup'), j.estimated_completion;

-- 3. Repair history: completed jobs with their completion note.
SELECT j.job_id, CONCAT(c.first_name, ' ', c.last_name) AS customer, j.date_completed, j.completion_note
FROM REPAIR_JOB j
JOIN APPOINTMENT a ON a.appointment_id = j.appointment_id
JOIN VEHICLE     v ON v.vehicle_id     = a.vehicle_id
JOIN CUSTOMER    c ON c.customer_id    = v.customer_id
WHERE j.repair_status = 'Completed'
ORDER BY j.date_completed DESC;

-- 4. Service asked for vs service actually done on each job.
SELECT j.job_id, req.service_name AS requested, done.service_name AS performed,
       done.standard_price AS current_standard_price
FROM REPAIR_JOB j
JOIN APPOINTMENT a ON a.appointment_id = j.appointment_id
JOIN SERVICE req  ON req.service_id  = a.service_id
JOIN SERVICE done ON done.service_id = j.service_id
ORDER BY j.job_id DESC;

-- 5. Revenue by service (from issued invoices).
SELECT s.service_name, COUNT(i.invoice_id) AS invoices, SUM(i.service_charge) AS labor, SUM(i.parts_charge) AS parts,
       SUM(i.total_amount) AS billed
FROM INVOICE i
JOIN REPAIR_JOB j ON j.job_id = i.job_id
JOIN SERVICE    s ON s.service_id = j.service_id
GROUP BY s.service_name
ORDER BY billed DESC;

-- 6. Parts required for one job (change the job ID).
SELECT p.part_id, p.part_name, p.quantity, p.unit_price, p.quantity * p.unit_price AS line_total,
       p.part_status, p.date_requested, p.date_received
FROM REQUIRED_PART p
WHERE p.job_id = 1024
ORDER BY p.part_id;

-- 7. Jobs ready to bill (Ready for Pickup or Completed, no invoice yet) with calculated charges.
SELECT j.job_id, j.repair_status, s.standard_price AS service_charge,
       (SELECT COALESCE(SUM(p.quantity * p.unit_price), 0) FROM REQUIRED_PART p WHERE p.job_id = j.job_id) AS parts_charge
FROM REPAIR_JOB j
JOIN SERVICE s ON s.service_id = j.service_id
LEFT JOIN INVOICE i ON i.job_id = j.job_id
WHERE j.repair_status IN ('Ready for Pickup', 'Completed') AND i.invoice_id IS NULL;

-- 8. Invoice register (total_amount = subtotal_amount - discount_amount + tax_amount, enforced by a CHECK).
SELECT i.invoice_id, CONCAT(c.first_name, ' ', c.last_name) AS customer, i.job_id, i.invoice_date,
       i.service_charge, i.parts_charge, i.subtotal_amount, i.discount_amount, i.tax_amount, i.total_amount, i.payment_status
FROM INVOICE i
JOIN REPAIR_JOB  j ON j.job_id         = i.job_id
JOIN APPOINTMENT a ON a.appointment_id = j.appointment_id
JOIN VEHICLE     v ON v.vehicle_id     = a.vehicle_id
JOIN CUSTOMER    c ON c.customer_id    = v.customer_id
ORDER BY i.invoice_date DESC;

-- 9. Monthly billing report (same numbers as the Analytics page).
SELECT DATE_FORMAT(invoice_date, '%Y-%m') AS month, COUNT(*) AS invoices, SUM(total_amount) AS billed,
       SUM(CASE WHEN payment_status = 'Paid' THEN total_amount ELSE 0 END) AS paid
FROM INVOICE
GROUP BY month
ORDER BY month DESC;

-- 10. Loyalty program: membership and completed visits per customer.
SELECT c.customer_id, CONCAT(c.first_name, ' ', c.last_name) AS customer, c.is_member, c.member_since,
       COUNT(j.job_id) AS completed_visits
FROM CUSTOMER c
LEFT JOIN VEHICLE     v ON v.customer_id    = c.customer_id
LEFT JOIN APPOINTMENT a ON a.vehicle_id     = v.vehicle_id
LEFT JOIN REPAIR_JOB  j ON j.appointment_id = a.appointment_id AND j.repair_status = 'Completed'
GROUP BY c.customer_id, customer, c.is_member, c.member_since
ORDER BY completed_visits DESC;

-- 11. Open password-reset requests and who handled the last ones (CUSTOMER → ADMIN).
SELECT c.customer_id, c.username, c.reset_requested, c.reset_request_date,
       CONCAT(ad.first_name, ' ', ad.last_name) AS handled_by
FROM CUSTOMER c
LEFT JOIN ADMIN ad ON ad.admin_id = c.reset_handled_by
WHERE c.reset_requested = TRUE OR c.reset_handled_by IS NOT NULL;
