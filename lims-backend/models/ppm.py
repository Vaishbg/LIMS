"""models/ppm.py - PPM Supervisor data models"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class PPMQuotationItem(BaseModel):
    """Single item in PPM quotation"""
    sl_no: int
    sample_activity: str
    specification: Optional[str] = None
    hsn_sac_code: Optional[str] = None
    qty: float
    unit: str
    unit_rate: float
    total_cost: float

class PPMQuotationCreate(BaseModel):
    """Create new PPM quotation"""
    quotation_id: int = 0  # 0 for direct entry, >0 for reference to supervisor quotation
    ppm_quotation_no: str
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
    place_of_work: str
    scope_of_work: str
    validity_period: str
    payment_terms: str
    delivery_period: str
    terms_conditions: Optional[str] = None
    bank_name: str = "State Bank of India"
    account_no: str = "10521862015"
    ifsc_code: str = "SBIN0003297"
    branch: str = "Yeshwanthpura"
    total_amount: float
    amount_in_words: str
    gst_amount: float
    items: List[PPMQuotationItem]

class PPMQuotationResponse(BaseModel):
    """PPM quotation response"""
    id: int
    ppm_quotation_no: str
    quotation_id: int
    date: str
    customer_details: str
    contact_person: str
    subject: str
    total_amount: float
    status: str
    created_at: datetime
    created_by: str

class SupervisorApprovedQuotation(BaseModel):
    """Quotation approved by Supervisor"""
    id: int
    enq_no: str
    customer_details: str
    contact_person: str
    subject: str
    total_amount: float
    status: str
    supervisor_approved_at: Optional[datetime]
    supervisor_approved_by: Optional[str]
    ppm_status: str