from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from config.database import get_db_engine
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

router = APIRouter(prefix="/api/approvals", tags=["Approvals"])
engine = get_db_engine()


class ApprovalRequest(BaseModel):
    calibration_id: int
    calibration_type: str  # 'autocollimator' or 'clinometer'
    action: str  # 'approve' or 'reject'
    remarks: Optional[str] = None
    scientist_id: str


@router.post("/submit")
def approve_or_reject_calibration(approval: ApprovalRequest):
    """
    Scientist approves or rejects a calibration report
    """
    try:
        with engine.begin() as conn:
            if approval.calibration_type == 'autocollimator':
                table = 'autocollimator_basic_info'
            elif approval.calibration_type == 'clinometer':
                table = 'clinometer_calibrations'
            else:
                raise HTTPException(400, "Invalid calibration type")
            
            # Verify calibration exists
            result = conn.execute(
                text(f"SELECT id FROM {table} WHERE id = :cal_id"),
                {"cal_id": approval.calibration_id}
            ).fetchone()
            
            if not result:
                raise HTTPException(404, "Calibration not found")
            
            # Update approval status
            status = 'approved' if approval.action == 'approve' else 'rejected'
            
            conn.execute(
                text(f"""
                    UPDATE {table}
                    SET approval_status = :status,
                        scientist_remarks = :remarks,
                        approved_by = :scientist_id,
                        approved_at = CURRENT_TIMESTAMP
                    WHERE id = :cal_id
                """),
                {
                    "status": status,
                    "remarks": approval.remarks,
                    "scientist_id": approval.scientist_id,
                    "cal_id": approval.calibration_id
                }
            )
            
            action_text = "approved" if approval.action == 'approve' else "rejected"
            return {
                "message": f"Calibration {action_text} successfully",
                "calibration_id": approval.calibration_id,
                "status": status
            }
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to process approval: {str(e)}")


@router.get("/calibration/{calibration_id}")
def get_calibration_approval_status(
    calibration_id: int,
    calibration_type: str = Query(..., description="autocollimator or clinometer")
):
    """
    Get approval status for a specific calibration
    """
    try:
        with engine.begin() as conn:
            if calibration_type == 'autocollimator':
                table = 'autocollimator_basic_info'
            else:
                table = 'clinometer_calibrations'
            
            result = conn.execute(
                text(f"""
                    SELECT approval_status, scientist_remarks, approved_by, approved_at
                    FROM {table}
                    WHERE id = :cal_id
                """),
                {"cal_id": calibration_id}
            ).fetchone()
            
            if not result:
                raise HTTPException(404, "Calibration not found")
            
            return {
                "calibration_id": calibration_id,
                "approval_status": result[0],
                "scientist_remarks": result[1],
                "approved_by": result[2],
                "approved_at": result[3].isoformat() if result[3] else None
            }
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to get approval status: {str(e)}")


@router.get("/po/{po_id}/calibrations")
def get_po_calibrations_with_approval(po_id: int):
    """
    Get all calibrations for a PO with their approval status
    """
    try:
        with engine.begin() as conn:
            calibrations = []
            
            # Get autocollimator calibrations
            auto_results = conn.execute(
                text("""
                    SELECT id, operator_employee_id, operator_name, 
                           approval_status, scientist_remarks, approved_by, approved_at,
                           created_at
                    FROM autocollimator_basic_info
                    WHERE po_id = :po_id
                    ORDER BY created_at DESC
                """),
                {"po_id": po_id}
            ).fetchall()
            
            for row in auto_results:
                calibrations.append({
                    "id": row[0],
                    "operator_employee_id": row[1],
                    "operator_name": row[2],
                    "approval_status": row[3] or 'pending',
                    "scientist_remarks": row[4],
                    "approved_by": row[5],
                    "approved_at": row[6].isoformat() if row[6] else None,
                    "created_at": row[7].isoformat() if row[7] else None,
                    "calibration_type": "autocollimator"
                })
            
            # Get clinometer calibrations
            clin_results = conn.execute(
                text("""
                    SELECT id, operator_employee_id, operator_name,
                           approval_status, scientist_remarks, approved_by, approved_at,
                           created_at
                    FROM clinometer_calibrations
                    WHERE po_id = :po_id
                    ORDER BY created_at DESC
                """),
                {"po_id": po_id}
            ).fetchall()
            
            for row in clin_results:
                calibrations.append({
                    "id": row[0],
                    "operator_employee_id": row[1],
                    "operator_name": row[2],
                    "approval_status": row[3] or 'pending',
                    "scientist_remarks": row[4],
                    "approved_by": row[5],
                    "approved_at": row[6].isoformat() if row[6] else None,
                    "created_at": row[7].isoformat() if row[7] else None,
                    "calibration_type": "clinometer"
                })
            
            return {
                "po_id": po_id,
                "calibrations": calibrations,
                "total": len(calibrations),
                "pending": len([c for c in calibrations if c['approval_status'] == 'pending']),
                "approved": len([c for c in calibrations if c['approval_status'] == 'approved']),
                "rejected": len([c for c in calibrations if c['approval_status'] == 'rejected'])
            }
            
    except Exception as e:
        raise HTTPException(500, f"Failed to get calibrations: {str(e)}")