from fastapi import APIRouter, HTTPException, Body
from sqlalchemy import text
from typing import Optional
from config.database import get_db_engine
from schemas.quotation import QuotationRequest, QuotationStatusUpdate

router = APIRouter(prefix="/api", tags=["Quotations"])

@router.post("/quotations")
def create_quotation(data: QuotationRequest):
    """Create a new quotation"""
    try:
        total_amount = sum(item.total_cost for item in data.details)
        engine = get_db_engine()
        
        query = text("""
            INSERT INTO quotations (
                centre, lab, enq_no, date, customer_details, contact_person,
                designation, department, mobile_number, phone_number, email_id,
                enquiry_ref, customer_code, gst_details, subject,
                activity_note_1, activity_note_2, activity_note_3, activity_note_4, activity_note_5,
                payment, delivery_period, place_of_work, ot_charges,
                terms_conditions_1, terms_conditions_2, created_by, total_amount, status
            ) VALUES (
                :centre, :lab, :enq_no, :date, :customer_details, :contact_person,
                :designation, :department, :mobile_number, :phone_number, :email_id,
                :enquiry_ref, :customer_code, :gst_details, :subject,
                :activity_note_1, :activity_note_2, :activity_note_3, :activity_note_4, :activity_note_5,
                :payment, :delivery_period, :place_of_work, :ot_charges,
                :terms_conditions_1, :terms_conditions_2, :created_by, :total_amount, 'Pending'
            ) RETURNING id
        """)
        
        with engine.begin() as conn:
            result = conn.execute(query, {
                "centre": data.centre,
                "lab": data.lab,
                "enq_no": data.enq_no,
                "date": data.date,
                "customer_details": data.customer_details,
                "contact_person": data.contact_person,
                "designation": data.designation,
                "department": data.department,
                "mobile_number": data.mobile_number,
                "phone_number": data.phone_number,
                "email_id": data.email_id,
                "enquiry_ref": data.enquiry_ref,
                "customer_code": data.customer_code,
                "gst_details": data.gst_details,
                "subject": data.subject,
                "activity_note_1": data.activity_note_1,
                "activity_note_2": data.activity_note_2,
                "activity_note_3": data.activity_note_3,
                "activity_note_4": data.activity_note_4,
                "activity_note_5": data.activity_note_5,
                "payment": data.payment,
                "delivery_period": data.delivery_period,
                "place_of_work": data.place_of_work,
                "ot_charges": data.ot_charges,
                "terms_conditions_1": data.terms_conditions_1,
                "terms_conditions_2": data.terms_conditions_2,
                "created_by": data.created_by,
                "total_amount": total_amount
            })
            
            quotation_id = result.fetchone()[0]
            
            # Insert quotation items
            for item in data.details:
                item_query = text("""
                    INSERT INTO quotation_items (
                        quotation_id, sample, description, specification,
                        qty, unit, unit_rate, total_cost
                    ) VALUES (
                        :quotation_id, :sample, :description, :specification,
                        :qty, :unit, :unit_rate, :total_cost
                    )
                """)
                
                conn.execute(item_query, {
                    "quotation_id": quotation_id,
                    "sample": item.sample,
                    "description": item.description,
                    "specification": item.specification,
                    "qty": item.qty,
                    "unit": item.unit,
                    "unit_rate": item.unit_rate,
                    "total_cost": item.total_cost
                })
        
        return {
            "message": "Quotation created successfully",
            "quotation_id": quotation_id,
            "status": "Pending"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to create quotation: {str(e)}")

@router.get("/quotations")
def get_quotations():
    """Get all quotations"""
    try:
        engine = get_db_engine()
        query = text("""
            SELECT 
                id, date, customer_details, contact_person, subject, 
                status, remarks, created_at, total_amount
            FROM quotations
            ORDER BY created_at DESC
        """)
        
        with engine.connect() as conn:
            result = conn.execute(query).fetchall()
        
        quotations = []
        for row in result:
            quotations.append({
                "id": row[0],
                "date": row[1],
                "customer_details": row[2],
                "contact_person": row[3],
                "subject": row[4],
                "status": row[5] if row[5] else "Pending",
                "remarks": row[6],
                "created_at": row[7].strftime("%Y-%m-%d %H:%M:%S") if row[7] else None,
                "total_amount": float(row[8]) if row[8] else 0
            })
        
        return {"quotations": quotations}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch quotations: {str(e)}")

@router.get("/quotations/{quotation_id}")
def get_quotation(quotation_id: int):
    """Get quotation by ID"""
    try:
        engine = get_db_engine()
        query = text("""
            SELECT * FROM quotations WHERE id = :id
        """)
        
        with engine.connect() as conn:
            result = conn.execute(query, {"id": quotation_id}).fetchone()
            
            if not result:
                raise HTTPException(status_code=404, detail="Quotation not found")
            
            items_query = text("""
                SELECT sample, description, specification, qty, unit, unit_rate, total_cost
                FROM quotation_items
                WHERE quotation_id = :quotation_id
            """)
            
            items_result = conn.execute(items_query, {"quotation_id": quotation_id}).fetchall()
        
        items = []
        for item in items_result:
            items.append({
                "sample": item[0],
                "description": item[1],
                "specification": item[2],
                "qty": float(item[3]) if item[3] else 0,
                "unit": item[4],
                "unit_rate": float(item[5]) if item[5] else 0,
                "total_cost": float(item[6]) if item[6] else 0
            })
        
        quotation = {
            "id": result[0],
            "centre": result[1],
            "lab": result[2],
            "enq_no": result[3],
            "date": result[4],
            "customer_details": result[5],
            "contact_person": result[6],
            "designation": result[7],
            "department": result[8],
            "mobile_number": result[9],
            "phone_number": result[10],
            "email_id": result[11],
            "enquiry_ref": result[12],
            "customer_code": result[13],
            "gst_details": result[14],
            "subject": result[15],
            "activity_note_1": result[16],
            "activity_note_2": result[17],
            "activity_note_3": result[18],
            "activity_note_4": result[19],
            "activity_note_5": result[20],
            "payment": result[21],
            "delivery_period": result[22],
            "place_of_work": result[23],
            "ot_charges": result[24],
            "terms_conditions_1": result[25],
            "terms_conditions_2": result[26],
            "status": result[27] if result[27] else "Pending",
            "remarks": result[28],
            "created_by": result[29],
            "total_amount": float(result[31]) if result[31] else 0,
            "items": items
        }
        
        return quotation
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch quotation: {str(e)}")

"""
Add this updated endpoint to your existing routes/quotation.py file
Replace the existing update_quotation_status endpoint with this one
"""

@router.put("/quotations/{quotation_id}/status")
def update_quotation_status(
    quotation_id: int, 
    update_data: dict = Body(...)
):
    """Update quotation status and remarks by supervisor"""
    try:
        status = update_data.get("status")
        remarks = update_data.get("remarks", "")
        approved_by = update_data.get("approved_by", "SUPERVISOR")
        
        if not status:
            raise HTTPException(status_code=400, detail="Status is required")
        
        # Validate status values
        valid_statuses = ["Pending", "Approved", "Rejected"]
        if status not in valid_statuses:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
            )
        
        engine = get_db_engine()
        
        # Check if quotation exists
        check_query = text("SELECT id FROM quotations WHERE id = :id")
        with engine.connect() as conn:
            result = conn.execute(check_query, {"id": quotation_id}).fetchone()
            if not result:
                raise HTTPException(status_code=404, detail="Quotation not found")
        
        # Update quotation with supervisor approval fields
        update_query = text("""
            UPDATE quotations
            SET supervisor_status = :status, 
                supervisor_remarks = :remarks,
                supervisor_approved_by = :approved_by,
                supervisor_approved_at = CASE 
                    WHEN :status = 'Approved' THEN CURRENT_TIMESTAMP 
                    ELSE NULL 
                END,
                status = :status,
                remarks = :remarks
            WHERE id = :id
        """)
        
        with engine.begin() as conn:
            conn.execute(update_query, {
                "id": quotation_id,
                "status": status,
                "remarks": remarks,
                "approved_by": approved_by
            })
        
        return {
            "message": f"Quotation status updated to {status} successfully",
            "quotation_id": quotation_id,
            "status": status,
            "remarks": remarks
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to update status: {str(e)}")