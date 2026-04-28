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
from schemas.autocollimator import (
    AutocollimatorCalibrationCreate,
    AutocollimatorCalibrationResponse,
)

router = APIRouter(prefix="/api/autocollimator/calibrations", tags=["Autocollimator"])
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


def _row_to_response(conn, calibration_id: int) -> AutocollimatorCalibrationResponse:
    calibration_row = conn.execute(
        text("""
            SELECT id, po_id, operator_employee_id, operator_name, created_by, ulr_number,
                   certificate_number, report_issued_date, customer_details,
                   item_description, identification_number, serial_number,
                   dc_number, dc_number_dated, po_number, po_number_dated,
                   calibration_date, calibration_place, reference_document_is,
                   reference_document_wp, temperature, uncertainty, created_at
            FROM autocollimator_basic_info
            WHERE id = :calibration_id
        """),
        {"calibration_id": calibration_id}
    ).fetchone()

    if not calibration_row:
        raise HTTPException(status_code=404, detail="Calibration not found")

    # Fetch equipment details
    equipment_rows = conn.execute(
        text("""
            SELECT equipment_detail
            FROM autocollimator_equipment_details
            WHERE basic_info_id = :calibration_id
            ORDER BY id
        """),
        {"calibration_id": calibration_id}
    ).fetchall()

    # Fetch X-axis calibrations (no sl_no column - use id for ordering)
    x_axis_rows = conn.execute(
        text("""
            SELECT id, nominal_angle, positive_direction, negative_direction
            FROM autocollimator_x_axis
            WHERE basic_info_id = :calibration_id
            ORDER BY id
        """),
        {"calibration_id": calibration_id}
    ).fetchall()

    # Fetch Y-axis calibrations (no sl_no column - use id for ordering)
    y_axis_rows = conn.execute(
        text("""
            SELECT id, nominal_angle, positive_direction, negative_direction
            FROM autocollimator_y_axis
            WHERE basic_info_id = :calibration_id
            ORDER BY id
        """),
        {"calibration_id": calibration_id}
    ).fetchall()

    x_axis = [
        {
            "nominal_angle": row[1],
            "positive_direction": row[2],
            "negative_direction": row[3]
        }
        for row in x_axis_rows
    ]

    y_axis = [
        {
            "nominal_angle": row[1],
            "positive_direction": row[2],
            "negative_direction": row[3]
        }
        for row in y_axis_rows
    ]

    equipment_details = [
        {"id": idx + 1, "equipment_detail": row[0]}
        for idx, row in enumerate(equipment_rows)
    ]

    return AutocollimatorCalibrationResponse(
        id=calibration_row[0],
        po_id=calibration_row[1],
        operator_employee_id=calibration_row[2],
        operator_name=calibration_row[3],
        created_by=calibration_row[4],
        ulr_number=calibration_row[5],
        certificate_number=calibration_row[6],
        report_issued_date=calibration_row[7],
        customer_details=calibration_row[8],
        item_description=calibration_row[9],
        identification_number=calibration_row[10],
        serial_number=calibration_row[11],
        dc_number=calibration_row[12],
        dc_number_dated=calibration_row[13],
        po_number=calibration_row[14],
        po_number_dated=calibration_row[15],
        calibration_date=calibration_row[16],
        calibration_place=calibration_row[17],
        reference_document_is=calibration_row[18],
        reference_document_wp=calibration_row[19],
        temperature=calibration_row[20],
        uncertainty=calibration_row[21],
        equipment_details=equipment_details,
        created_at=calibration_row[22],
        x_axis_calibrations=x_axis,
        y_axis_calibrations=y_axis,
    )


@router.post("", response_model=AutocollimatorCalibrationResponse)
def create_autocollimator_calibration(
    payload: AutocollimatorCalibrationCreate,
    po_id: int = Query(..., description="Purchase order ID"),
    operator_id: Optional[str] = Query(None, description="Employee ID of operator submitting the calibration"),
    operator_name: Optional[str] = Query(None, description="Operator display name"),
):
    print(f"\n{'='*60}")
    print(f"CREATE CALIBRATION REQUEST")
    print(f"PO ID: {po_id}")
    print(f"Operator ID: {operator_id}")
    print(f"Operator Name: {operator_name}")
    print(f"{'='*60}\n")
    
    if not payload.x_axis_calibrations or not payload.y_axis_calibrations:
        raise HTTPException(
            status_code=400,
            detail="At least one entry is required for both X and Y axis calibrations",
        )

    calibration_id = None
    
    try:
        # Transaction: Insert calibration data and axis measurements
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

            current_operator_id = operator_id or (assigned_operator_ids[0] if assigned_operator_ids else None)
            if not current_operator_id:
                print("ERROR: Operator information missing")
                raise HTTPException(status_code=400, detail="Operator information missing")

            if operator_name:
                current_operator_name = operator_name
            else:
                op_row = conn.execute(
                    text("SELECT name FROM employees WHERE employee_id = :emp_id"),
                    {"emp_id": current_operator_id}
                ).fetchone()
                current_operator_name = op_row[0] if op_row and op_row[0] else "Operator"

            print(f"Using Operator: {current_operator_name} (ID: {current_operator_id})")

            # Set operator status to In Progress when they start
            print("\nStep 1.5: Setting operator status to In Progress...")
            set_operator_status(conn, po_id, current_operator_id, 'In Progress')

            calibration = payload.calibration_details
            
            print("\nStep 2: Inserting basic info record...")
            try:
                insert_row = conn.execute(
                    text("""
                        INSERT INTO autocollimator_basic_info (
                            po_id, operator_employee_id, operator_name, created_by, ulr_number,
                            certificate_number, report_issued_date, customer_details,
                            item_description, identification_number, serial_number,
                            dc_number, dc_number_dated, po_number, po_number_dated,
                            calibration_date, calibration_place, reference_document_is,
                            reference_document_wp, temperature, uncertainty
                        )
                        VALUES (
                            :po_id, :operator_employee_id, :operator_name, :created_by, :ulr_number,
                            :certificate_number, :report_issued_date, :customer_details,
                            :item_description, :identification_number, :serial_number,
                            :dc_number, :dc_number_dated, :po_number, :po_number_dated,
                            :calibration_date, :calibration_place, :reference_document_is,
                            :reference_document_wp, :temperature, :uncertainty
                        )
                        RETURNING id
                    """),
                    {
                        "po_id": po_id,
                        "operator_employee_id": current_operator_id,
                        "operator_name": current_operator_name,
                        "created_by": current_operator_name,  # Only current operator's name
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
                    },
                ).fetchone()
                
                calibration_id = insert_row[0]
                print(f"✓ Basic info record created with ID: {calibration_id}")
            except Exception as e:
                print(f"ERROR inserting basic info: {str(e)}")
                raise

            print("\nStep 2.5: Inserting equipment details...")
            try:
                if calibration.equipment_details:
                    for eq_detail in calibration.equipment_details:
                        if eq_detail.strip():
                            conn.execute(
                                text("""
                                    INSERT INTO autocollimator_equipment_details (basic_info_id, equipment_detail)
                                    VALUES (:basic_info_id, :equipment_detail)
                                """),
                                {
                                    "basic_info_id": calibration_id,
                                    "equipment_detail": eq_detail.strip()
                                }
                            )
                    print(f"✓ {len([e for e in calibration.equipment_details if e.strip()])} equipment details inserted")
            except Exception as e:
                print(f"ERROR inserting equipment details: {str(e)}")
                raise

            print("\nStep 3: Inserting X-axis calibrations...")
            try:
                for measurement in payload.x_axis_calibrations:
                    conn.execute(
                        text("""
                            INSERT INTO autocollimator_x_axis (
                                basic_info_id, nominal_angle, 
                                positive_direction, negative_direction
                            ) VALUES (
                                :basic_info_id, :nominal_angle,
                                :positive_direction, :negative_direction
                            )
                        """),
                        {
                            "basic_info_id": calibration_id,
                            "nominal_angle": measurement.nominal_angle,
                            "positive_direction": measurement.positive_direction,
                            "negative_direction": measurement.negative_direction,
                        },
                    )
                print(f"✓ {len(payload.x_axis_calibrations)} X-axis calibrations inserted")
            except Exception as e:
                print(f"ERROR inserting X-axis calibrations: {str(e)}")
                raise

            print("\nStep 4: Inserting Y-axis calibrations...")
            try:
                for measurement in payload.y_axis_calibrations:
                    conn.execute(
                        text("""
                            INSERT INTO autocollimator_y_axis (
                                basic_info_id, nominal_angle, 
                                positive_direction, negative_direction
                            ) VALUES (
                                :basic_info_id, :nominal_angle,
                                :positive_direction, :negative_direction
                            )
                        """),
                        {
                            "basic_info_id": calibration_id,
                            "nominal_angle": measurement.nominal_angle,
                            "positive_direction": measurement.positive_direction,
                            "negative_direction": measurement.negative_direction,
                        },
                    )
                print(f"✓ {len(payload.y_axis_calibrations)} Y-axis calibrations inserted")
            except Exception as e:
                print(f"ERROR inserting Y-axis calibrations: {str(e)}")
                raise

            print("\nStep 5: Setting operator status to Completed...")
            try:
                set_operator_status(conn, po_id, current_operator_id, 'Completed')
                print(f"✓ Operator {current_operator_id} status set to Completed")
            except Exception as e:
                print(f"ERROR setting operator status: {str(e)}")
                raise

            print("\nStep 6: Updating PO status (multi-operator logic)...")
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
        
        print("\nStep 6: Fetching response data...")
        # After transaction commits, fetch and return response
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


@router.get("/{calibration_id}", response_model=AutocollimatorCalibrationResponse)
def get_autocollimator_calibration(calibration_id: int):
    try:
        with engine.begin() as conn:
            return _row_to_response(conn, calibration_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch calibration: {exc}") from exc


@router.get("/po/{po_id}")
def get_calibrations_for_po(po_id: int):
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT id
                    FROM autocollimator_basic_info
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