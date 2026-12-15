-- Synthetic demo data only. No real members, providers or policies.
BEGIN TRANSACTION;
CREATE TABLE "patientDetails" (
    patient_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    date_of_birth TEXT,
    gender TEXT
);
INSERT INTO "patientDetails" VALUES('PAT-10492','Ananya Rao','1992-04-22','F');
INSERT INTO "patientDetails" VALUES('PAT-20001','Rahul Mehta','1985-09-10','M');
INSERT INTO "patientDetails" VALUES('PAT-30002','Sara Khan','1978-01-30','F');
CREATE TABLE "policyDetails" (
    policy_number TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    plan_name TEXT,
    insurer_name TEXT,
    settlement_mode TEXT,
    deductible_remaining REAL,
    copay_percentage REAL,
    coverage_start TEXT,
    coverage_end TEXT
);
INSERT INTO "policyDetails" VALUES('POL-IND-000001','PAT-10492','Comprehensive Care Plus','StarShield Health','reimbursement',1500.0,10.0,'2026-01-01','2026-12-31');
INSERT INTO "policyDetails" VALUES('POL-IND-000002','PAT-20001','Basic Shield','StarShield Health','cashless',5000.0,20.0,'2025-01-01','2026-06-30');
INSERT INTO "policyDetails" VALUES('POL-IND-000003','PAT-30002','Family Plus','StarShield Health','reimbursement',0.0,0.0,'2026-01-01',NULL);
INSERT INTO "policyDetails" VALUES('POL-IND-773910','PAT-10492','Comprehensive Care Plus','StarShield Health','reimbursement',1500.0,10.0,'2026-01-01','2026-12-31');
CREATE TABLE "providerDetails" (
    provider_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    npi_or_reg_id TEXT,
    specialty TEXT,
    in_network INTEGER,
    street TEXT,
    city TEXT,
    state TEXT,
    postal_code TEXT,
    country TEXT
);
INSERT INTO "providerDetails" VALUES('PRV-5555','Apex Diagnostic & Specialty Clinic','REG-TS-55412','Internal Medicine',1,'14 Jubilee Hills Road','Hyderabad','Telangana','500033','IN');
INSERT INTO "providerDetails" VALUES('PRV-6666','Lakeview Family Care','REG-KA-77120','General Practice',0,'22 Lake Road','Bengaluru','Karnataka','560001','IN');
INSERT INTO "providerDetails" VALUES('PRV-7777','City Heart Institute','1003000126','Cardiology',1,'500 Main Street','Springfield','Illinois','62701','US');
INSERT INTO "providerDetails" VALUES('PRV-3091','Apex Diagnostic & Specialty Clinic','REG-TS-55412','Internal Medicine',1,'14 Jubilee Hills Road','Hyderabad','Telangana','500033','IN');
CREATE INDEX idx_provider_npi ON "providerDetails" (npi_or_reg_id);
COMMIT;
