from sqlalchemy import create_engine, text

# Database configuration
DATABASE_URL = "postgresql://postgres:1234@localhost:5432/limsdb"

# Create database engine
engine = create_engine(DATABASE_URL)


def add_po_unique_constraint():
    """Add unique constraint to po_number"""
    with engine.begin() as conn:
        try:
            # First check if constraint exists
            result = conn.execute(text("""
                SELECT 1 FROM pg_constraint 
                WHERE conname = 'purchase_orders_po_number_unique'
            """)).fetchone()
            
            if not result:
                conn.execute(text("""
                    ALTER TABLE purchase_orders 
                    ADD CONSTRAINT purchase_orders_po_number_unique UNIQUE (po_number)
                """))
                print("✅ Added unique po_number constraint")
            else:
                print("ℹ️ Unique po_number constraint already exists")
        except Exception as e:
            print(f"ℹ️ Constraint handling: {e}")


def ensure_purchase_orders_columns():
    """Ensure purchase_orders table has columns for scientist workflow"""
    with engine.begin() as conn:
        # Add assigned_operator column (TEXT for comma-separated operator IDs)
        # Ensure it's nullable since supervisor-created POs don't have operators yet
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'purchase_orders' AND column_name = 'assigned_operator'
                ) THEN
                    ALTER TABLE purchase_orders ADD COLUMN assigned_operator TEXT;
                ELSE
                    -- Ensure column is nullable
                    ALTER TABLE purchase_orders ALTER COLUMN assigned_operator TYPE TEXT;
                    ALTER TABLE purchase_orders ALTER COLUMN assigned_operator DROP NOT NULL;
                END IF;
            END$$;
        """))

        # Add workflow_stage column
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'purchase_orders' AND column_name = 'workflow_stage'
                ) THEN
                    ALTER TABLE purchase_orders ADD COLUMN workflow_stage VARCHAR(50) DEFAULT 'supervisor_created';
                END IF;
            END$$;
        """))

        # Add scientist_assigned_to column
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'purchase_orders' AND column_name = 'scientist_assigned_to'
                ) THEN
                    ALTER TABLE purchase_orders ADD COLUMN scientist_assigned_to VARCHAR(50);
                END IF;
            END$$;
        """))

        # Add scientist_completed_at timestamp
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'purchase_orders' AND column_name = 'scientist_completed_at'
                ) THEN
                    ALTER TABLE purchase_orders ADD COLUMN scientist_completed_at TIMESTAMP;
                END IF;
            END$$;
        """))

        # Remove deprecated columns
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'purchase_orders' AND column_name = 'assigned_operator_name'
                ) THEN
                    ALTER TABLE purchase_orders DROP COLUMN assigned_operator_name;
                END IF;

                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'purchase_orders' AND column_name = 'assigned_operators'
                ) THEN
                    ALTER TABLE purchase_orders DROP COLUMN assigned_operators;
                END IF;
            END$$;
        """))
        print("✅ Ensured purchase_orders columns configured for scientist workflow")


def update_autocollimator_approval_columns():
    """Add approval fields to autocollimator_basic_info"""
    with engine.begin() as conn:
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'autocollimator_basic_info' AND column_name = 'approval_status'
                ) THEN
                    ALTER TABLE autocollimator_basic_info 
                    ADD COLUMN approval_status VARCHAR(50) DEFAULT 'pending';
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'autocollimator_basic_info' AND column_name = 'scientist_remarks'
                ) THEN
                    ALTER TABLE autocollimator_basic_info 
                    ADD COLUMN scientist_remarks TEXT;
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'autocollimator_basic_info' AND column_name = 'approved_by'
                ) THEN
                    ALTER TABLE autocollimator_basic_info 
                    ADD COLUMN approved_by VARCHAR(50);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'autocollimator_basic_info' AND column_name = 'approved_at'
                ) THEN
                    ALTER TABLE autocollimator_basic_info 
                    ADD COLUMN approved_at TIMESTAMP;
                END IF;
            END$$;
        """))
        print("✅ Added approval columns to autocollimator_basic_info")


def update_clinometer_approval_columns():
    """Add approval fields to clinometer_calibrations"""
    with engine.begin() as conn:
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'clinometer_calibrations' AND column_name = 'approval_status'
                ) THEN
                    ALTER TABLE clinometer_calibrations 
                    ADD COLUMN approval_status VARCHAR(50) DEFAULT 'pending';
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'clinometer_calibrations' AND column_name = 'scientist_remarks'
                ) THEN
                    ALTER TABLE clinometer_calibrations 
                    ADD COLUMN scientist_remarks TEXT;
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'clinometer_calibrations' AND column_name = 'approved_by'
                ) THEN
                    ALTER TABLE clinometer_calibrations 
                    ADD COLUMN approved_by VARCHAR(50);
                END IF;
                
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'clinometer_calibrations' AND column_name = 'approved_at'
                ) THEN
                    ALTER TABLE clinometer_calibrations 
                    ADD COLUMN approved_at TIMESTAMP;
                END IF;
            END$$;
        """))
        print("✅ Added approval columns to clinometer_calibrations")


def fix_autocollimator_axis_constraints():
    """Fix foreign key constraints for autocollimator axis tables"""
    with engine.begin() as conn:
        # Fix X-AXIS table
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'autocollimator_x_axis')
                   AND EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'autocollimator_basic_info') THEN
                    
                    IF EXISTS (
                        SELECT 1 FROM information_schema.columns
                        WHERE table_name = 'autocollimator_x_axis' AND column_name = 'sl_no'
                    ) THEN
                        ALTER TABLE autocollimator_x_axis DROP COLUMN sl_no;
                    END IF;
                    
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
                    
                    IF EXISTS (
                        SELECT 1 FROM pg_constraint 
                        WHERE conname = 'autocollimator_x_axis_calibration_id_fkey'
                    ) THEN
                        ALTER TABLE autocollimator_x_axis 
                        DROP CONSTRAINT autocollimator_x_axis_calibration_id_fkey;
                    END IF;
                    
                    DELETE FROM autocollimator_x_axis
                    WHERE basic_info_id NOT IN (SELECT id FROM autocollimator_basic_info);
                    
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint 
                        WHERE conname = 'autocollimator_x_axis_basic_info_id_fkey'
                    ) THEN
                        ALTER TABLE autocollimator_x_axis
                        ADD CONSTRAINT autocollimator_x_axis_basic_info_id_fkey
                        FOREIGN KEY (basic_info_id) REFERENCES autocollimator_basic_info(id) ON DELETE CASCADE;
                    END IF;
                END IF;
            END$$;
        """))
        
        # Fix Y-AXIS table
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'autocollimator_y_axis')
                   AND EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'autocollimator_basic_info') THEN
                    
                    IF EXISTS (
                        SELECT 1 FROM information_schema.columns
                        WHERE table_name = 'autocollimator_y_axis' AND column_name = 'sl_no'
                    ) THEN
                        ALTER TABLE autocollimator_y_axis DROP COLUMN sl_no;
                    END IF;
                    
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
                    
                    IF EXISTS (
                        SELECT 1 FROM pg_constraint 
                        WHERE conname = 'autocollimator_y_axis_calibration_id_fkey'
                    ) THEN
                        ALTER TABLE autocollimator_y_axis 
                        DROP CONSTRAINT autocollimator_y_axis_calibration_id_fkey;
                    END IF;
                    
                    DELETE FROM autocollimator_y_axis
                    WHERE basic_info_id NOT IN (SELECT id FROM autocollimator_basic_info);
                    
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint 
                        WHERE conname = 'autocollimator_y_axis_basic_info_id_fkey'
                    ) THEN
                        ALTER TABLE autocollimator_y_axis
                        ADD CONSTRAINT autocollimator_y_axis_basic_info_id_fkey
                        FOREIGN KEY (basic_info_id) REFERENCES autocollimator_basic_info(id) ON DELETE CASCADE;
                    END IF;
                END IF;
            END$$;
        """))
        print("✅ Fixed autocollimator axis table constraints")


def init_db():
    """Initialize all database tables"""
    with engine.begin() as conn:

        # EMPLOYEES
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS employees (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                employee_id VARCHAR(50) UNIQUE NOT NULL,
                role VARCHAR(50) NOT NULL,
                password VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # QUOTATIONS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS quotations (
                id SERIAL PRIMARY KEY,
                centre VARCHAR(100),
                lab VARCHAR(100),
                enq_no VARCHAR(100),
                date VARCHAR(50),
                customer_details TEXT,
                contact_person VARCHAR(255),
                designation VARCHAR(255),
                department VARCHAR(255),
                mobile_number VARCHAR(20),
                phone_number VARCHAR(20),
                email_id VARCHAR(255),
                enquiry_ref VARCHAR(255),
                customer_code VARCHAR(100),
                gst_details VARCHAR(255),
                subject TEXT,
                activity_note_1 TEXT,
                activity_note_2 TEXT,
                activity_note_3 TEXT,
                activity_note_4 TEXT,
                activity_note_5 TEXT,
                payment TEXT,
                delivery_period VARCHAR(255),
                place_of_work VARCHAR(255),
                ot_charges VARCHAR(255),
                terms_conditions_1 VARCHAR(255),
                terms_conditions_2 VARCHAR(255),
                status VARCHAR(50) DEFAULT 'Pending',
                remarks TEXT,
                created_by VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                total_amount DECIMAL(10,2)
            )
        """))

        # QUOTATION ITEMS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS quotation_items (
                id SERIAL PRIMARY KEY,
                quotation_id INTEGER REFERENCES quotations(id) ON DELETE CASCADE,
                sample VARCHAR(255),
                description TEXT,
                specification TEXT,
                qty DECIMAL(10,2),
                unit VARCHAR(50),
                unit_rate DECIMAL(10,2),
                total_cost DECIMAL(10,2),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # CALIBRATION CHARGES
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS calibration_charges (
                id SERIAL PRIMARY KEY,
                sl_no VARCHAR(50) UNIQUE NOT NULL,
                particulars TEXT NOT NULL,
                specifications TEXT,
                scope TEXT,
                charges_2020 DECIMAL(10,2) DEFAULT 0.0,
                charges_2023 DECIMAL(10,2) DEFAULT 0.0,
                increase DECIMAL(10,2) DEFAULT 0.0,
                nabl VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # PPM QUOTATIONS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS ppm_quotations (
                id SERIAL PRIMARY KEY,
                quotation_no VARCHAR(100) UNIQUE NOT NULL,
                date VARCHAR(50),
                customer_details TEXT,
                contact_person VARCHAR(255),
                designation VARCHAR(255),
                department VARCHAR(255),
                mobile_number VARCHAR(20),
                phone_number VARCHAR(20),
                email_id VARCHAR(255),
                enquiry_ref VARCHAR(255),
                customer_code VARCHAR(100),
                gst_details VARCHAR(255),
                subject TEXT,
                activity_note TEXT,
                place_of_work VARCHAR(255),
                scope_of_work TEXT,
                delivery_period VARCHAR(255),
                payment_terms TEXT,
                validity_period VARCHAR(255),
                original_quotation_id INTEGER REFERENCES quotations(id),
                total_amount DECIMAL(10,2),
                created_by VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # PPM QUOTATION ITEMS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS ppm_quotation_items (
                id SERIAL PRIMARY KEY,
                ppm_quotation_id INTEGER REFERENCES ppm_quotations(id) ON DELETE CASCADE,
                sl_no INTEGER,
                sample VARCHAR(255),
                specification TEXT,
                hsn_sac_code VARCHAR(50),
                qty DECIMAL(10,2),
                unit VARCHAR(50),
                unit_rate DECIMAL(10,2),
                total_cost DECIMAL(10,2),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # PURCHASE ORDERS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS purchase_orders (
                id SERIAL PRIMARY KEY,
                po_number VARCHAR(100) NOT NULL,
                customer_details TEXT NOT NULL,
                product_name VARCHAR(255),
                quantity DECIMAL(10,2),
                equipment_details TEXT,
                remarks TEXT,
                status VARCHAR(50) DEFAULT 'Pending',
                workflow_stage VARCHAR(50) DEFAULT 'supervisor_created',
                scientist_assigned_to VARCHAR(50),
                scientist_completed_at TIMESTAMP,
                created_by VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        ensure_purchase_orders_columns()

        # PO EQUIPMENT ITEMS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS po_equipment_items (
                id SERIAL PRIMARY KEY,
                po_id INTEGER NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
                equipment_name VARCHAR(255) NOT NULL,
                specification TEXT,
                quantity DECIMAL(10,2) NOT NULL,
                unit VARCHAR(50) DEFAULT 'Nos',
                remarks TEXT,
                assigned_operators TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'po_equipment_items' AND column_name = 'assigned_operators'
                ) THEN
                    ALTER TABLE po_equipment_items ADD COLUMN assigned_operators TEXT;
                END IF;
            END$$;
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_po_equipment_po_id 
            ON po_equipment_items(po_id)
        """))

        # AUTOCOLLIMATOR BASIC INFO
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS autocollimator_basic_info (
                id SERIAL PRIMARY KEY,
                po_id INTEGER NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
                operator_employee_id VARCHAR(50) NOT NULL,
                operator_name VARCHAR(255),
                created_by VARCHAR(255),
                ulr_number VARCHAR(100) NOT NULL,
                certificate_number VARCHAR(100) NOT NULL,
                report_issued_date VARCHAR(50) NOT NULL,
                customer_details TEXT,
                item_description TEXT NOT NULL,
                identification_number VARCHAR(255) NOT NULL,
                serial_number VARCHAR(255) NOT NULL,
                dc_number VARCHAR(100) NOT NULL,
                dc_number_dated VARCHAR(100) NOT NULL,
                po_number VARCHAR(100) NOT NULL,
                po_number_dated VARCHAR(100) NOT NULL,
                calibration_date VARCHAR(50) NOT NULL,
                calibration_place VARCHAR(255) NOT NULL,
                reference_document_is VARCHAR(255) NOT NULL,
                reference_document_wp VARCHAR(255) NOT NULL,
                temperature VARCHAR(100) NOT NULL,
                uncertainty VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # AUTOCOLLIMATOR EQUIPMENT DETAILS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS autocollimator_equipment_details (
                id SERIAL PRIMARY KEY,
                basic_info_id INTEGER NOT NULL REFERENCES autocollimator_basic_info(id) ON DELETE CASCADE,
                equipment_detail TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # DROP OLD TABLE
        conn.execute(text("""
            DROP TABLE IF EXISTS autocollimator_mechanical_calibrations CASCADE
        """))

        # AUTOCOLLIMATOR X-AXIS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS autocollimator_x_axis (
                id SERIAL PRIMARY KEY,
                basic_info_id INTEGER NOT NULL,
                nominal_angle VARCHAR(100) NOT NULL,
                positive_direction VARCHAR(100) NOT NULL,
                negative_direction VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # AUTOCOLLIMATOR Y-AXIS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS autocollimator_y_axis (
                id SERIAL PRIMARY KEY,
                basic_info_id INTEGER NOT NULL,
                nominal_angle VARCHAR(100) NOT NULL,
                positive_direction VARCHAR(100) NOT NULL,
                negative_direction VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # Fix constraints AFTER tables are created
        fix_autocollimator_axis_constraints()
        
        # Create indexes AFTER fixing constraints
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_x_axis_basic_info_id 
            ON autocollimator_x_axis(basic_info_id)
        """))
        
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_y_axis_basic_info_id 
            ON autocollimator_y_axis(basic_info_id)
        """))

        # CLINOMETER CALIBRATIONS
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS clinometer_calibrations (
                id SERIAL PRIMARY KEY,
                po_id INTEGER NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
                operator_employee_id VARCHAR(50) NOT NULL,
                operator_name VARCHAR(255),
                ulr_number VARCHAR(100) NOT NULL,
                certificate_number VARCHAR(100) NOT NULL,
                report_issued_date VARCHAR(50) NOT NULL,
                customer_details TEXT,
                item_description TEXT NOT NULL,
                identification_number VARCHAR(255) NOT NULL,
                serial_number VARCHAR(255) NOT NULL,
                dc_number VARCHAR(100) NOT NULL,
                dc_number_dated VARCHAR(100) NOT NULL,
                po_number VARCHAR(100) NOT NULL,
                po_number_dated VARCHAR(100) NOT NULL,
                calibration_date VARCHAR(50) NOT NULL,
                calibration_place VARCHAR(255) NOT NULL,
                reference_document_is VARCHAR(255) NOT NULL,
                reference_document_wp VARCHAR(255) NOT NULL,
                temperature VARCHAR(100) NOT NULL,
                uncertainty VARCHAR(100) NOT NULL,
                equipment_details TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            DO $$
            BEGIN
                BEGIN
                    ALTER TABLE clinometer_calibrations
                    ALTER COLUMN equipment_details TYPE TEXT
                    USING COALESCE(equipment_details::text, '');
                EXCEPTION WHEN others THEN
                    NULL;
                END;
            END$$;
        """))

        # CLINOMETER BUBBLE
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS clinometer_bubble (
                id SERIAL PRIMARY KEY,
                calibration_id INTEGER NOT NULL REFERENCES clinometer_calibrations(id) ON DELETE CASCADE,
                leftside_scale_reading VARCHAR(100) NOT NULL,
                leftside_calibrated_values VARCHAR(100) NOT NULL,
                rightside_scale_reading VARCHAR(100) NOT NULL,
                rightside_calibrated_values VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_clinometer_bubble_calibration_id 
            ON clinometer_bubble(calibration_id)
        """))

        # CLINOMETER DRUM SCALE
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS clinometer_drum_scale (
                id SERIAL PRIMARY KEY,
                calibration_id INTEGER NOT NULL REFERENCES clinometer_calibrations(id) ON DELETE CASCADE,
                scale_reading VARCHAR(100) NOT NULL,
                calibrated_values VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_clinometer_drum_calibration_id 
            ON clinometer_drum_scale(calibration_id)
        """))

        # CLINOMETER MAIN SCALE
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS clinometer_main_scale (
                id SERIAL PRIMARY KEY,
                calibration_id INTEGER NOT NULL REFERENCES clinometer_calibrations(id) ON DELETE CASCADE,
                scale_reading VARCHAR(100) NOT NULL,
                clockwise_calibrated_values VARCHAR(100) NOT NULL,
                counter_clockwise_calibrated_values VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_clinometer_main_calibration_id 
            ON clinometer_main_scale(calibration_id)
        """))

        # INDEXES FOR PURCHASE ORDERS
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint 
                    WHERE conname = 'purchase_orders_po_number_unique'
                ) THEN
                    ALTER TABLE purchase_orders 
                    ADD CONSTRAINT purchase_orders_po_number_unique UNIQUE (po_number);
                END IF;
            EXCEPTION WHEN others THEN
                NULL;
            END$$;
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_po_status 
            ON purchase_orders(status)
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_po_workflow_stage 
            ON purchase_orders(workflow_stage)
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_po_scientist_assigned 
            ON purchase_orders(scientist_assigned_to)
        """))

        # OPERATOR STATUS TRACKING
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS operator_po_status (
                id SERIAL PRIMARY KEY,
                po_id INTEGER NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
                operator_employee_id VARCHAR(50) NOT NULL,
                status VARCHAR(50) DEFAULT 'Pending',
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(po_id, operator_employee_id)
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_operator_po_status_po_id 
            ON operator_po_status(po_id)
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_operator_po_status_operator 
            ON operator_po_status(operator_employee_id)
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_autocollimator_equipment_basic_info_id 
            ON autocollimator_equipment_details(basic_info_id)
        """))

    # ADD APPROVAL COLUMNS
    update_autocollimator_approval_columns()
    update_clinometer_approval_columns()

    print("✅ All tables created successfully with scientist workflow and approval system support")


def migrate_duplicate_po_numbers():
    """Migrate existing duplicate PO numbers to single rows with comma-separated operators"""
    with engine.begin() as conn:
        duplicates = conn.execute(text("""
            SELECT po_number, COUNT(*) as cnt
            FROM purchase_orders
            GROUP BY po_number
            HAVING COUNT(*) > 1
        """)).fetchall()
        
        if not duplicates:
            print("ℹ️ No duplicate PO numbers to migrate")
            return
        
        print(f"Found {len(duplicates)} duplicate PO numbers to migrate")
        
        for dup in duplicates:
            po_number = dup[0]
            
            rows = conn.execute(text("""
                SELECT id, assigned_operator, status
                FROM purchase_orders
                WHERE po_number = :po_number
                ORDER BY created_at ASC
            """), {"po_number": po_number}).fetchall()
            
            if len(rows) <= 1:
                continue
            
            keep_id = rows[0][0]
            operators = []
            has_in_progress = False
            all_completed = True
            
            for row in rows:
                assigned_ids = []
                if row[1]:
                    assigned_ids = [op.strip() for op in row[1].split(",") if op.strip()]
                
                status = row[2]
                
                for op_id in assigned_ids:
                    if op_id not in operators:
                        operators.append(op_id)
                    
                if status == 'In Progress':
                    has_in_progress = True
                if status != 'Completed':
                    all_completed = False
            
            if all_completed:
                merged_status = 'Completed'
            elif has_in_progress:
                merged_status = 'In Progress'
            else:
                merged_status = 'Pending'
            
            conn.execute(text("""
                UPDATE purchase_orders
                SET assigned_operator = :operators,
                    status = :status,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = :keep_id
            """), {
                "operators": ",".join(operators),
                "status": merged_status,
                "keep_id": keep_id
            })
            
            other_ids = [row[0] for row in rows[1:]]
            for other_id in other_ids:
                conn.execute(text("""
                    DELETE FROM purchase_orders WHERE id = :id
                """), {"id": other_id})
            
            print(f"✅ Merged PO {po_number}: {len(rows)} rows → 1 row with operators: {','.join(operators)}")
        
        print("✅ Migration complete")


def get_db_engine():
    return engine


def run_full_setup():
    """Run complete database setup including migrations"""
    print("Initializing database with scientist workflow and approval system...")
    init_db()
    add_po_unique_constraint()
    migrate_duplicate_po_numbers()
    print("\n📋 Database setup complete with scientist workflow and approval system support!")


if __name__ == "__main__":
    run_full_setup()