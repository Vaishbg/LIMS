import json
import re
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text

from config.database import get_db_engine
from routes.po_utils import (
    get_completed_operator_ids, 
    calculate_po_status, 
    set_operator_status,
    get_in_progress_operator_ids
)
from schemas.clinometer import (
    ClinometerCalibrationCreate,
    ClinometerCalibrationResponse,
)

router = APIRouter(prefix="/api/clinometer/calibrations", tags=["Clinometer"])
engine = get_db_engine()


def _parse_equipment_details(raw_value) -> List[str]:
    """Parse equipment details, returning clean strings without brackets/quotes"""
    if raw_value is None:
        return []
    if isinstance(raw_value, list):
        return [str(item).strip() for item in raw_value if item]
    if isinstance(raw_value, str):
        # First try to parse as JSON (for old data)
        try:
            parsed = json.loads(raw_value)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if item]
            return [str(parsed).strip()] if parsed else []
        except (TypeError, json.JSONDecodeError):
            if raw_value.strip():
                parts = re.split(r'[,\\n]+', raw_value)
                return [item.strip() for item in parts if item.strip()]
            return []
    return []


def _row_to_response(conn, calibration_id: int) -> ClinometerCalibrationResponse:
    calibration_row = conn.execute(
        text("""
            SELECT id, po_id, operator_employee_id, operator_name, ulr_number,
                   certificate_number, report_issued_date, customer_details,
                   item_description, identification_number, serial_number,
                   dc_number, dc_number_dated, po_number, po_number_dated,
                   calibration_date, calibration_place, reference_document_is,
                   reference_document_wp, temperature, uncertainty,
                   equipment_details, created_at
            FROM clinometer_calibrations
            WHERE id = :calibration_id
        """),
        {"calibration_id": calibration_id}
    ).fetchone()

    if not calibration_row:
        raise HTTPException(status_code=404, detail="Calibration not found")

    # Fetch Bubble calibrations
    bubble_rows = conn.execute(
        text("""
            SELECT id, leftside_scale_reading, leftside_calibrated_values,
                   rightside_scale_reading, rightside_calibrated_values
            FROM clinometer_bubble
            WHERE calibration_id = :calibration_id
            ORDER BY id
        """),
        {"calibration_id": calibration_id}
    ).fetchall()

    # Fetch Drum Scale calibrations
    drum_rows = conn.execute(
        text("""
            SELECT id, scale_reading, calibrated_values
            FROM clinometer_drum_scale
            WHERE calibration_id = :calibration_id
            ORDER BY id
        """),
        {"calibration_id": calibration_id}
    ).fetchall()

    # Fetch Main Scale calibrations
    main_rows = conn.execute(
        text("""
            SELECT id, scale_reading, clockwise_calibrated_values, counter_clockwise_calibrated_values
            FROM clinometer_main_scale
            WHERE calibration_id = :calibration_id
            ORDER BY id
        """),
        {"calibration_id": calibration_id}
    ).fetchall()

    bubble_calibrations = [
        {
            "leftside_scale_reading": row[1],
            "leftside_calibrated_values": row[2],
            "rightside_scale_reading": row[3],
            "rightside_calibrated_values": row[4]
        }
        for row in bubble_rows
    ]

    drum_scale_calibrations = [
        {
            "scale_reading": row[1],
            "calibrated_values": row[2]
        }
        for row in drum_rows
    ]

    main_scale_calibrations = [
        {
            "scale_reading": row[1],
            "clockwise_calibrated_values": row[2],
            "counter_clockwise_calibrated_values": row[3]
        }
        for row in main_rows
    ]

    equipment_details = [
        {"id": idx + 1, "equipment_detail": detail}
        for idx, detail in enumerate(_parse_equipment_details(calibration_row[21]))
    ]

    return ClinometerCalibrationResponse(
        id=calibration_row[0],
        po_id=calibration_row[1],
        operator_employee_id=calibration_row[2],
        operator_name=calibration_row[3],
        ulr_number=calibration_row[4],
        certificate_number=calibration_row[5],
        report_issued_date=calibration_row[6],
        customer_details=calibration_row[7],
        item_description=calibration_row[8],
        identification_number=calibration_row[9],
        serial_number=calibration_row[10],
        dc_number=calibration_row[11],
        dc_number_dated=calibration_row[12],
        po_number=calibration_row[13],
        po_number_dated=calibration_row[14],
        calibration_date=calibration_row[15],
        calibration_place=calibration_row[16],
        reference_document_is=calibration_row[17],
        reference_document_wp=calibration_row[18],
        temperature=calibration_row[19],
        uncertainty=calibration_row[20],
        equipment_details=equipment_details,
        created_at=calibration_row[22],
        bubble_calibrations=bubble_calibrations,
        drum_scale_calibrations=drum_scale_calibrations,
        main_scale_calibrations=main_scale_calibrations,
    )


@router.post("", response_model=ClinometerCalibrationResponse)
def create_clinometer_calibration(
    payload: ClinometerCalibrationCreate,
    po_id: int = Query(..., description="Purchase order ID"),
    operator_id: Optional[str] = Query(None, description="Employee ID of operator submitting the calibration"),
    operator_name: Optional[str] = Query(None, description="Operator display name"),
):
    print(f"\n{'='*60}")
    print(f"CREATE CLINOMETER CALIBRATION REQUEST")
    print(f"PO ID: {po_id}")
    print(f"Operator ID: {operator_id}")
    print(f"Operator Name: {operator_name}")
    print(f"{'='*60}\n")
    
    if not payload.bubble_calibrations and not payload.drum_scale_calibrations and not payload.main_scale_calibrations:
        raise HTTPException(
            status_code=400,
            detail="At least one calibration measurement is required",
        )

    calibration_id = None
    
    try:
        with engine.begin() as conn:
            print("Step 1: Fetching PO details...")
            po_row = conn.execute(
                text("""
                    SELECT id, po_number, assigned_operator
                    FROM purchase_orders
                    WHERE id = :po_id
                """),
                {"po_id": po_id},
            ).fetchone()

            if not po_row:
                print(f"ERROR: PO not found with ID {po_id}")
                raise HTTPException(status_code=404, detail="Purchase order not found")

            print(f"PO Found: ID={po_row[0]}, Number={po_row[1]}, Operator={po_row[2]}")

            assigned_operator_ids = []
            if po_row[2]:
                assigned_operator_ids = [op.strip() for op in po_row[2].split(",") if op.strip()]

            # Use the specific operator who is submitting, not all assigned operators
            current_operator_id = operator_id or (assigned_operator_ids[0] if assigned_operator_ids else None)
            if not current_operator_id:
                print("ERROR: Operator information missing")
                raise HTTPException(status_code=400, detail="Operator information missing")

            # Use only the current operator's name (not all assigned names)
            if operator_name:
                operator_display_name = operator_name
            else:
                op_row = conn.execute(
                    text("SELECT name FROM employees WHERE employee_id = :emp_id"),
                    {"emp_id": current_operator_id}
                ).fetchone()
                operator_display_name = op_row[0] if op_row and op_row[0] else "Operator"
            print(f"Using Operator: {operator_display_name} (ID: {current_operator_id})")

            # Set operator status to In Progress when they start
            print("\nStep 1.5: Setting operator status to In Progress...")
            set_operator_status(conn, po_id, current_operator_id, 'In Progress')

            calibration = payload.calibration_details
            
            print("\nStep 2: Inserting clinometer calibration record...")
            try:
                insert_row = conn.execute(
                    text("""
                        INSERT INTO clinometer_calibrations (
                            po_id, operator_employee_id, operator_name, ulr_number,
                            certificate_number, report_issued_date, customer_details,
                            item_description, identification_number, serial_number,
                            dc_number, dc_number_dated, po_number, po_number_dated,
                            calibration_date, calibration_place, reference_document_is,
                            reference_document_wp, temperature, uncertainty, equipment_details
                        )
                        VALUES (
                            :po_id, :operator_employee_id, :operator_name, :ulr_number,
                            :certificate_number, :report_issued_date, :customer_details,
                            :item_description, :identification_number, :serial_number,
                            :dc_number, :dc_number_dated, :po_number, :po_number_dated,
                            :calibration_date, :calibration_place, :reference_document_is,
                            :reference_document_wp, :temperature, :uncertainty, :equipment_details
                        )
                        RETURNING id
                    """),
                    {
                        "po_id": po_id,
                        "operator_employee_id": current_operator_id,
                        "operator_name": operator_display_name,
                        "ulr_number": calibration.ulr_number,
                        "certificate_number": calibration.certificate_number,
                        "report_issued_date": calibration.report_issued_date,
                        "customer_details": calibration.customer_details,
                        "item_description": calibration.item_description,
                        "identification_number": calibration.identification_number,
                        "serial_number": calibration.serial_number,
                        "dc_number": calibration.dc_number,
                        "dc_number_dated": calibration.dc_number_dated,
                        "po_number": calibration.po_number,
                        "po_number_dated": calibration.po_number_dated,
                        "calibration_date": calibration.calibration_date,
                        "calibration_place": calibration.calibration_place,
                        "reference_document_is": calibration.reference_document_is,
                        "reference_document_wp": calibration.reference_document_wp,
                        "temperature": calibration.temperature,
                        "uncertainty": calibration.uncertainty,
                        # Store equipment details as comma-separated string, not JSON array
                        "equipment_details": ", ".join(calibration.equipment_details) if calibration.equipment_details else "",
                    },
                ).fetchone()
                
                calibration_id = insert_row[0]
                print(f"✓ Clinometer calibration record created with ID: {calibration_id}")
            except Exception as e:
                print(f"ERROR inserting calibration: {str(e)}")
                raise

            print("\nStep 3: Inserting Bubble calibrations...")
            try:
                for measurement in payload.bubble_calibrations:
                    conn.execute(
                        text("""
                            INSERT INTO clinometer_bubble (
                                calibration_id, leftside_scale_reading, leftside_calibrated_values,
                                rightside_scale_reading, rightside_calibrated_values
                            ) VALUES (
                                :calibration_id, :leftside_scale_reading, :leftside_calibrated_values,
                                :rightside_scale_reading, :rightside_calibrated_values
                            )
                        """),
                        {
                            "calibration_id": calibration_id,
                            "leftside_scale_reading": measurement.leftside_scale_reading,
                            "leftside_calibrated_values": measurement.leftside_calibrated_values,
                            "rightside_scale_reading": measurement.rightside_scale_reading,
                            "rightside_calibrated_values": measurement.rightside_calibrated_values,
                        },
                    )
                print(f"✓ {len(payload.bubble_calibrations)} Bubble calibrations inserted")
            except Exception as e:
                print(f"ERROR inserting Bubble calibrations: {str(e)}")
                raise

            print("\nStep 4: Inserting Drum Scale calibrations...")
            try:
                for measurement in payload.drum_scale_calibrations:
                    conn.execute(
                        text("""
                            INSERT INTO clinometer_drum_scale (
                                calibration_id, scale_reading, calibrated_values
                            ) VALUES (
                                :calibration_id, :scale_reading, :calibrated_values
                            )
                        """),
                        {
                            "calibration_id": calibration_id,
                            "scale_reading": measurement.scale_reading,
                            "calibrated_values": measurement.calibrated_values,
                        },
                    )
                print(f"✓ {len(payload.drum_scale_calibrations)} Drum Scale calibrations inserted")
            except Exception as e:
                print(f"ERROR inserting Drum Scale calibrations: {str(e)}")
                raise

            print("\nStep 5: Inserting Main Scale calibrations...")
            try:
                for measurement in payload.main_scale_calibrations:
                    conn.execute(
                        text("""
                            INSERT INTO clinometer_main_scale (
                                calibration_id, scale_reading, clockwise_calibrated_values,
                                counter_clockwise_calibrated_values
                            ) VALUES (
                                :calibration_id, :scale_reading, :clockwise_calibrated_values,
                                :counter_clockwise_calibrated_values
                            )
                        """),
                        {
                            "calibration_id": calibration_id,
                            "scale_reading": measurement.scale_reading,
                            "clockwise_calibrated_values": measurement.clockwise_calibrated_values,
                            "counter_clockwise_calibrated_values": measurement.counter_clockwise_calibrated_values,
                        },
                    )
                print(f"✓ {len(payload.main_scale_calibrations)} Main Scale calibrations inserted")
            except Exception as e:
                print(f"ERROR inserting Main Scale calibrations: {str(e)}")
                raise

            print("\nStep 6: Setting operator status to Completed...")
            try:
                set_operator_status(conn, po_id, current_operator_id, 'Completed')
                print(f"✓ Operator {current_operator_id} status set to Completed")
            except Exception as e:
                print(f"ERROR setting operator status: {str(e)}")
                raise

            print("\nStep 7: Updating PO status (multi-operator logic)...")
            try:
                po_data = conn.execute(
                    text("""
                        SELECT assigned_operator FROM purchase_orders WHERE id = :po_id
                    """),
                    {"po_id": po_id}
                ).fetchone()
                
                assigned_operators = []
                if po_data and po_data[0]:
                    assigned_operators = [op.strip() for op in po_data[0].split(",") if op.strip()]
                
                completed_ids = get_completed_operator_ids(conn, po_id)
                in_progress_ids = get_in_progress_operator_ids(conn, po_id)
                total_operators = len(assigned_operators)
                
                new_status = calculate_po_status(assigned_operators, completed_ids, in_progress_ids)
                
                result = conn.execute(
                    text("""
                        UPDATE purchase_orders
                        SET status = :status, updated_at = CURRENT_TIMESTAMP
                        WHERE id = :po_id
                    """),
                    {"po_id": po_id, "status": new_status},
                )
                print(f"✓ PO status updated to '{new_status}' (completed: {len(completed_ids)}/{total_operators})")
            except Exception as e:
                print(f"ERROR updating PO status: {str(e)}")
                raise
        
        print("\nStep 7: Fetching response data...")
        with engine.begin() as conn:
            response = _row_to_response(conn, calibration_id)
            print("✓ Response generated successfully\n")
            return response
            
    except HTTPException as he:
        print(f"\n❌ HTTP Exception: {he.detail}\n")
        raise
    except Exception as exc:
        print(f"\n❌ UNEXPECTED ERROR: {str(exc)}")
        import traceback
        print("\nFull traceback:")
        traceback.print_exc()
        print()
        raise HTTPException(status_code=500, detail=f"Failed to create calibration: {str(exc)}") from exc


@router.get("/{calibration_id}", response_model=ClinometerCalibrationResponse)
def get_clinometer_calibration(calibration_id: int):
    try:
        with engine.begin() as conn:
            return _row_to_response(conn, calibration_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch calibration: {exc}") from exc


@router.get("/po/{po_id}")
def get_clinometer_calibrations_for_po(po_id: int):
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT id
                    FROM clinometer_calibrations
                    WHERE po_id = :po_id
                    ORDER BY created_at DESC
                """),
                {"po_id": po_id},
            ).fetchall()

            calibrations = [
                _row_to_response(conn, row[0]) for row in rows
            ]

            return {"calibrations": calibrations, "total": len(calibrations)}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch calibrations for PO: {exc}") from exc

