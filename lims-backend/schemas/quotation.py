from pydantic import BaseModel
from typing import List, Optional

class QuotationItem(BaseModel):
    """Schema for quotation item"""
    sample: str
    description: str
    specification: str
    qty: float
    unit: str
    unit_rate: float
    total_cost: float

class QuotationRequest(BaseModel):
    """Schema for creating quotation"""
    centre: str
    lab: str
    enq_no: Optional[str] = None
    date: str
    customer_details: str
    contact_person: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    mobile_number: Optional[str] = None
    phone_number: Optional[str] = None
    email_id: Optional[str] = None
    enquiry_ref: Optional[str] = None
    customer_code: Optional[str] = None
    gst_details: Optional[str] = None
    subject: str
    details: List[QuotationItem]
    activity_note_1: Optional[str] = None
    activity_note_2: Optional[str] = None
    activity_note_3: Optional[str] = None
    activity_note_4: Optional[str] = None
    activity_note_5: Optional[str] = None
    payment: Optional[str] = None
    delivery_period: Optional[str] = None
    place_of_work: Optional[str] = None
    ot_charges: Optional[str] = None
    terms_conditions_1: Optional[str] = None
    terms_conditions_2: Optional[str] = None
    created_by: str

class QuotationStatusUpdate(BaseModel):
    """Schema for updating quotation status"""
    status: str  # "Approved", "Rejected", or "Pending"
    remarks: Optional[str] = ""