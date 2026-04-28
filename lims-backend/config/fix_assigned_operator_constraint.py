"""
Fix script to make assigned_operator column nullable in purchase_orders table
Run this once to fix the NOT NULL constraint issue
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.database import get_db_engine
from sqlalchemy import text

def fix_assigned_operator_constraint():
    """Remove NOT NULL constraint from assigned_operator column"""
    engine = get_db_engine()
    with engine.begin() as conn:
        try:
            # Check if column exists and has NOT NULL constraint
            result = conn.execute(text("""
                SELECT is_nullable 
                FROM information_schema.columns 
                WHERE table_name = 'purchase_orders' 
                AND column_name = 'assigned_operator'
            """))
            
            row = result.fetchone()
            if row:
                is_nullable = row[0]
                if is_nullable == 'NO':
                    print("Removing NOT NULL constraint from assigned_operator column...")
                    conn.execute(text("""
                        ALTER TABLE purchase_orders 
                        ALTER COLUMN assigned_operator DROP NOT NULL
                    """))
                    print("✅ Successfully removed NOT NULL constraint")
                else:
                    print("✅ Column is already nullable")
            else:
                print("⚠️ Column 'assigned_operator' does not exist. It will be created as nullable.")
                
        except Exception as e:
            print(f"❌ Error fixing constraint: {e}")
            raise

if __name__ == "__main__":
    print("Fixing assigned_operator constraint...")
    fix_assigned_operator_constraint()
    print("Done!")

