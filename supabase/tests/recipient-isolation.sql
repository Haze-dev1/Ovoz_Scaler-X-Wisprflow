-- Transactional fixture: all rows are rolled back. No real Auth users required.
BEGIN;
INSERT INTO ovoz.demo_patients (id,name,age,location,timezone,synthetic)
 VALUES ('rls-fixture-a','Fictional A',67,'Fixture','Asia/Kolkata',0),
        ('rls-fixture-b','Fictional B',67,'Fixture','Asia/Kolkata',0);
INSERT INTO ovoz.recipient_access (user_id,patient_id) VALUES
 ('00000000-0000-4000-8000-000000000001','rls-fixture-a'),
 ('00000000-0000-4000-8000-000000000002','rls-fixture-b');
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claim.sub','00000000-0000-4000-8000-000000000001',true);
DO $$ BEGIN
 IF (SELECT count(*) FROM ovoz.demo_patients WHERE id='rls-fixture-a') != 1 THEN RAISE EXCEPTION 'Own row not visible'; END IF;
 IF (SELECT count(*) FROM ovoz.demo_patients WHERE id='rls-fixture-b') != 0 THEN RAISE EXCEPTION 'Cross-recipient row exposed'; END IF;
 IF (SELECT count(*) FROM ovoz.demo_patients WHERE synthetic=1) != 0 THEN RAISE EXCEPTION 'Synthetic data exposed through recipient role'; END IF;
 BEGIN
  UPDATE ovoz.demo_patients SET name='unexpected' WHERE id='rls-fixture-b';
  RAISE EXCEPTION 'Direct recipient mutation was allowed';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
 BEGIN
  INSERT INTO ovoz.recipient_access VALUES ('00000000-0000-4000-8000-000000000001','rls-fixture-b');
  RAISE EXCEPTION 'Recipient reassignment was allowed';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
RESET ROLE;
SET LOCAL ROLE anon;
DO $$ BEGIN
 BEGIN
  PERFORM * FROM ovoz.demo_patients;
  RAISE EXCEPTION 'Anonymous access was allowed';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
RESET ROLE;
ROLLBACK;
