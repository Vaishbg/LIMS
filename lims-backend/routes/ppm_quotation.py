from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from config.database import get_db_engine
from sqlalchemy import text
from datetime import datetime

router = APIRouter(prefix="/api/ppm-quotations", tags=["PPM Quotations"])

# Pydantic models
class PPMQuotationItem(BaseModel):
    sl_no: int
    sample: str
    specification: Optional[str] = None
    hsn_sac_code: Optional[str] = None
    qty: float
    unit: str
    unit_rate: float
    total_cost: float

class PPMQuotationCreate(BaseModel):
    quotation_no: str
    date: str
    customer_details: str
    contact_person: str
    designation: Optional[str] = None
    department: Optional[str] = None
    mobile_number: Optional[str] = None
    phone_number: Optional[str] = None
    email_id: Optional[str] = None
    enquiry_ref: Optional[str] = None
    customer_code: Optional[str] = None
    gst_details: Optional[str] = None
    subject: str
    activity_note: Optional[str] = None
    place_of_work: Optional[str] = None
    scope_of_work: Optional[str] = None
    delivery_period: Optional[str] = None
    payment_terms: Optional[str] = None
    validity_period: Optional[str] = None
    original_quotation_id: int
    items: List[PPMQuotationItem]
    created_by: str

# Get all approved quotations for PPM Supervisor (excluding those already used for PPM quotations)
@router.get("/approved-quotations")
def get_approved_quotations():
    """Get all approved quotations for PPM Supervisor to view (excluding already used ones)"""
    engine = get_db_engine()
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT 
                    q.id, 
                    q.customer_details, 
                    q.contact_person, 
                    q.subject, 
                    q.date,
                    q.enq_no,
                    q.status,
                    q.total_amount
                FROM quotations q
                WHERE q.status = 'Approved'
                AND q.id NOT IN (
                    SELECT DISTINCT original_quotation_id 
                    FROM ppm_quotations 
                    WHERE original_quotation_id IS NOT NULL
                )
                ORDER BY q.created_at DESC
            """))
            
            quotations = []
            for row in result:
                quotations.append({
                    "id": row[0],
                    "customer_details": row[1],
                    "contact_person": row[2],
                    "subject": row[3],
                    "date": row[4],
                    "enq_no": row[5],
                    "status": row[6],
                    "total_amount": float(row[7]) if row[7] else 0.0
                })
            
            return {"quotations": quotations}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

# Get single quotation details
@router.get("/quotation/{quotation_id}")
def get_quotation_details(quotation_id: int):
    """Get detailed information of a specific quotation"""
    engine = get_db_engine()
    
    try:
        with engine.connect() as conn:
            # Get quotation details
            result = conn.execute(text("""
                SELECT * FROM quotations WHERE id = :id
            """), {"id": quotation_id})
            
            row = result.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Quotation not found")
            
            quotation = {
                "id": row[0],
                "centre": row[1],
                "lab": row[2],
                "enq_no": row[3],
                "date": row[4],
                "customer_details": row[5],
                "contact_person": row[6],
                "designation": row[7],
                "department": row[8],
                "mobile_number": row[9],
                "phone_number": row[10],
                "email_id": row[11],
                "enquiry_ref": row[12],
                "customer_code": row[13],
                "gst_details": row[14],
                "subject": row[15],
                "activity_note_1": row[16],
                "activity_note_2": row[17],
                "activity_note_3": row[18],
                "activity_note_4": row[19],
                "activity_note_5": row[20],
                "payment": row[21],
                "delivery_period": row[22],
                "place_of_work": row[23],
                "ot_charges": row[24],
                "terms_conditions_1": row[25],
                "terms_conditions_2": row[26],
                "status": row[27],
                "remarks": row[28],
                "created_by": row[29],
                "created_at": str(row[30]) if row[30] else None,
                "total_amount": float(row[31]) if row[31] else 0.0
            }
            
            # Get quotation items
            items_result = conn.execute(text("""
                SELECT * FROM quotation_items WHERE quotation_id = :id
            """), {"id": quotation_id})
            
            items = []
            for item_row in items_result:
                items.append({
                    "id": item_row[0],
                    "quotation_id": item_row[1],
                    "sample": item_row[2],
                    "description": item_row[3],
                    "specification": item_row[4],
                    "qty": float(item_row[5]) if item_row[5] else 0.0,
                    "unit": item_row[6],
                    "unit_rate": float(item_row[7]) if item_row[7] else 0.0,
                    "total_cost": float(item_row[8]) if item_row[8] else 0.0
                })
            
            quotation["items"] = items
            return quotation
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

# Create new PPM quotation
@router.post("/create")
def create_ppm_quotation(quotation: PPMQuotationCreate):
    """Create a new PPM quotation"""
    engine = get_db_engine()
    
    try:
        with engine.begin() as conn:
            # Check if quotation number already exists
            check_result = conn.execute(text("""
                SELECT id FROM ppm_quotations WHERE quotation_no = :quotation_no
            """), {"quotation_no": quotation.quotation_no})
            
            if check_result.fetchone():
                raise HTTPException(status_code=400, detail="Quotation number already exists")
            
            # Calculate total amount
            total_amount = sum(item.total_cost for item in quotation.items)
            
            # Insert PPM quotation
            result = conn.execute(text("""
                INSERT INTO ppm_quotations (
                    quotation_no, date, customer_details, contact_person, 
                    designation, department, mobile_number, phone_number, 
                    email_id, enquiry_ref, customer_code, gst_details, 
                    subject, activity_note, place_of_work, scope_of_work, 
                    delivery_period, payment_terms, validity_period, 
                    original_quotation_id, total_amount, created_by
                ) VALUES (
                    :quotation_no, :date, :customer_details, :contact_person,
                    :designation, :department, :mobile_number, :phone_number,
                    :email_id, :enquiry_ref, :customer_code, :gst_details,
                    :subject, :activity_note, :place_of_work, :scope_of_work,
                    :delivery_period, :payment_terms, :validity_period,
                    :original_quotation_id, :total_amount, :created_by
                )
                RETURNING id
            """), {
                "quotation_no": quotation.quotation_no,
                "date": quotation.date,
                "customer_details": quotation.customer_details,
                "contact_person": quotation.contact_person,
                "designation": quotation.designation,
                "department": quotation.department,
                "mobile_number": quotation.mobile_number,
                "phone_number": quotation.phone_number,
                "email_id": quotation.email_id,
                "enquiry_ref": quotation.enquiry_ref,
                "customer_code": quotation.customer_code,
                "gst_details": quotation.gst_details,
                "subject": quotation.subject,
                "activity_note": quotation.activity_note,
                "place_of_work": quotation.place_of_work,
                "scope_of_work": quotation.scope_of_work,
                "delivery_period": quotation.delivery_period,
                "payment_terms": quotation.payment_terms,
                "validity_period": quotation.validity_period,
                "original_quotation_id": quotation.original_quotation_id,
                "total_amount": total_amount,
                "created_by": quotation.created_by
            })
            
            ppm_quotation_id = result.fetchone()[0]
            
            # Insert PPM quotation items
            for item in quotation.items:
                conn.execute(text("""
                    INSERT INTO ppm_quotation_items (
                        ppm_quotation_id, sl_no, sample, specification, 
                        hsn_sac_code, qty, unit, unit_rate, total_cost
                    ) VALUES (
                        :ppm_quotation_id, :sl_no, :sample, :specification,
                        :hsn_sac_code, :qty, :unit, :unit_rate, :total_cost
                    )
                """), {
                    "ppm_quotation_id": ppm_quotation_id,
                    "sl_no": item.sl_no,
                    "sample": item.sample,
                    "specification": item.specification,
                    "hsn_sac_code": item.hsn_sac_code,
                    "qty": item.qty,
                    "unit": item.unit,
                    "unit_rate": item.unit_rate,
                    "total_cost": item.total_cost
                })
            
            return {
                "message": "PPM Quotation created successfully",
                "ppm_quotation_id": ppm_quotation_id
            }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

# Get all PPM quotations
@router.get("/")
def get_all_ppm_quotations():
    """Get all PPM quotations"""
    engine = get_db_engine()
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT 
                    id, quotation_no, customer_details, contact_person, 
                    subject, date, total_amount, created_at
                FROM ppm_quotations 
                ORDER BY created_at DESC
            """))
            
            quotations = []
            for row in result:
                quotations.append({
                    "id": row[0],
                    "quotation_no": row[1],
                    "customer_details": row[2],
                    "contact_person": row[3],
                    "subject": row[4],
                    "date": row[5],
                    "total_amount": float(row[6]) if row[6] else 0.0,
                    "created_at": str(row[7]) if row[7] else None
                })
            
            return {"quotations": quotations}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

# Get single PPM quotation details
@router.get("/{ppm_quotation_id}")
def get_ppm_quotation_details(ppm_quotation_id: int):
    """Get detailed information of a specific PPM quotation"""
    engine = get_db_engine()
    
    try:
        with engine.connect() as conn:
            # Get PPM quotation details
            result = conn.execute(text("""
                SELECT * FROM ppm_quotations WHERE id = :id
            """), {"id": ppm_quotation_id})
            
            row = result.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="PPM Quotation not found")
            
            quotation = {
                "id": row[0],
                "quotation_no": row[1],
                "date": row[2],
                "customer_details": row[3],
                "contact_person": row[4],
                "designation": row[5],
                "department": row[6],
                "mobile_number": row[7],
                "phone_number": row[8],
                "email_id": row[9],
                "enquiry_ref": row[10],
                "customer_code": row[11],
                "gst_details": row[12],
                "subject": row[13],
                "activity_note": row[14],
                "place_of_work": row[15],
                "scope_of_work": row[16],
                "delivery_period": row[17],
                "payment_terms": row[18],
                "validity_period": row[19],
                "original_quotation_id": row[20],
                "total_amount": float(row[21]) if row[21] else 0.0,
                "created_by": row[22],
                "created_at": str(row[23]) if row[23] else None
            }
            
            # Get PPM quotation items
            items_result = conn.execute(text("""
                SELECT * FROM ppm_quotation_items WHERE ppm_quotation_id = :id
                ORDER BY sl_no
            """), {"id": ppm_quotation_id})
            
            items = []
            for item_row in items_result:
                items.append({
                    "id": item_row[0],
                    "ppm_quotation_id": item_row[1],
                    "sl_no": item_row[2],
                    "sample": item_row[3],
                    "specification": item_row[4],
                    "hsn_sac_code": item_row[5],
                    "qty": float(item_row[6]) if item_row[6] else 0.0,
                    "unit": item_row[7],
                    "unit_rate": float(item_row[8]) if item_row[8] else 0.0,
                    "total_cost": float(item_row[9]) if item_row[9] else 0.0
                })
            
            quotation["items"] = items
            return quotation
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")