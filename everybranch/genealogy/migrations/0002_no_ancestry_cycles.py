"""Reject ancestry cycles at the database level (SPEC §14, §47 "Family Tree" 8).

The application checks first (genealogy.integrity) and explains the problem in plain language.
This trigger is the backstop for any code path that forgets to.
"""

from django.db import migrations

FORWARD = """
CREATE OR REPLACE FUNCTION genealogy_parentchild_no_cycle() RETURNS trigger AS $$
DECLARE
    creates_cycle boolean;
BEGIN
    IF NEW.review_status <> 'accepted' THEN
        RETURN NEW;
    END IF;
    WITH RECURSIVE anc(id, depth) AS (
        SELECT parent_id, 1 FROM genealogy_parentchild
         WHERE child_id = NEW.parent_id AND review_status = 'accepted' AND id <> NEW.id
        UNION
        SELECT pc.parent_id, anc.depth + 1 FROM genealogy_parentchild pc
          JOIN anc ON pc.child_id = anc.id
         WHERE pc.review_status = 'accepted' AND pc.id <> NEW.id AND anc.depth < 500
    )
    SELECT EXISTS (SELECT 1 FROM anc WHERE id = NEW.child_id) INTO creates_cycle;
    IF creates_cycle THEN
        RAISE EXCEPTION 'ancestry cycle: person % would become their own ancestor', NEW.child_id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER genealogy_parentchild_no_cycle
    BEFORE INSERT OR UPDATE OF parent_id, child_id, review_status ON genealogy_parentchild
    FOR EACH ROW EXECUTE FUNCTION genealogy_parentchild_no_cycle();
"""

REVERSE = """
DROP TRIGGER IF EXISTS genealogy_parentchild_no_cycle ON genealogy_parentchild;
DROP FUNCTION IF EXISTS genealogy_parentchild_no_cycle();
"""


class Migration(migrations.Migration):
    dependencies = [("genealogy", "0001_initial")]

    operations = [migrations.RunSQL(FORWARD, REVERSE)]
