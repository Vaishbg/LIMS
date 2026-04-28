"""
Migration script to fix autocollimator foreign key constraints.
Run this script to update existing databases to use the new table structure.
"""
from config.database import get_db_engine
from sqlalchemy import text

def fix_autocollimator_constraints():
    """Fix foreign key constraints for autocollimator tables"""
    engine = get_db_engine()
    
    with engine.begin() as conn:
        print("Fixing autocollimator foreign key constraints...")
        
        # Fix x_axis table
        print("1. Fixing autocollimator_x_axis...")
        
        # First, drop old constraint if it exists
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM pg_constraint 
                    WHERE conname = 'autocollimator_x_axis_calibration_id_fkey'
                ) THEN
                    ALTER TABLE autocollimator_x_axis 
                    DROP CONSTRAINT autocollimator_x_axis_calibration_id_fkey;
                END IF;
            END$$;
        """))
        
        # Rename column if needed
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'autocollimator_x_axis' AND column_name = 'calibration_id'
                ) AND NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'autocollimator_x_axis' AND column_name = 'basic_info_id'
                ) THEN
                    ALTER TABLE autocollimator_x_axis 
                    RENAME COLUMN calibration_id TO basic_info_id;
                END IF;
            END$$;
        """))
        
        # Delete orphaned records (records that don't have a matching basic_info_id)
        result = conn.execute(text("""
            DELETE FROM autocollimator_x_axis 
            WHERE basic_info_id NOT IN (SELECT id FROM autocollimator_basic_info)
        """))
        print(f"   Deleted {result.rowcount} orphaned x_axis records")
        
        # Now add the new constraint
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint 
                    WHERE conname = 'autocollimator_x_axis_basic_info_id_fkey'
                ) THEN
                    ALTER TABLE autocollimator_x_axis
                    ADD CONSTRAINT autocollimator_x_axis_basic_info_id_fkey
                    FOREIGN KEY (basic_info_id) REFERENCES autocollimator_basic_info(id) ON DELETE CASCADE;
                END IF;
            END$$;
        """))
        
        # Fix y_axis table
        print("2. Fixing autocollimator_y_axis...")
        
        # First, drop old constraint if it exists
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM pg_constraint 
                    WHERE conname = 'autocollimator_y_axis_calibration_id_fkey'
                ) THEN
                    ALTER TABLE autocollimator_y_axis 
                    DROP CONSTRAINT autocollimator_y_axis_calibration_id_fkey;
                END IF;
            END$$;
        """))
        
        # Rename column if needed
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'autocollimator_y_axis' AND column_name = 'calibration_id'
                ) AND NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'autocollimator_y_axis' AND column_name = 'basic_info_id'
                ) THEN
                    ALTER TABLE autocollimator_y_axis 
                    RENAME COLUMN calibration_id TO basic_info_id;
                END IF;
            END$$;
        """))
        
        # Delete orphaned records (records that don't have a matching basic_info_id)
        result = conn.execute(text("""
            DELETE FROM autocollimator_y_axis 
            WHERE basic_info_id NOT IN (SELECT id FROM autocollimator_basic_info)
        """))
        print(f"   Deleted {result.rowcount} orphaned y_axis records")
        
        # Now add the new constraint
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint 
                    WHERE conname = 'autocollimator_y_axis_basic_info_id_fkey'
                ) THEN
                    ALTER TABLE autocollimator_y_axis
                    ADD CONSTRAINT autocollimator_y_axis_basic_info_id_fkey
                    FOREIGN KEY (basic_info_id) REFERENCES autocollimator_basic_info(id) ON DELETE CASCADE;
                END IF;
            END$$;
        """))
        
        print("✅ Foreign key constraints fixed successfully!")

if __name__ == "__main__":
    fix_autocollimator_constraints()

