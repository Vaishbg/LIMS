# schemas/purchase_order.py
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


class POEquipmentItem(BaseModel):
    equipment_name: str
    specification: Optional[str] = None
    quantity: float
    unit: str = "Nos"
    remarks: Optional[str] = None
    assigned_operators: Optional[str] = None  # comma-separated operator IDs


class POEquipmentItemResponse(POEquipmentItem):
    id: int
    po_id: int
    created_at: datetime


class PurchaseOrderCreate(BaseModel):
    po_number: str
    customer_details: str
    product_name: Optional[str] = None
    quantity: Optional[float] = None
    equipment_details: Optional[str] = None
    remarks: Optional[str] = None
    assigned_operator: Optional[str] = None  # comma-separated operator IDs
    equipment_items: Optional[List[POEquipmentItem]] = None


class PurchaseOrderResponse(BaseModel):
    id: int
    po_number: str
    customer_details: str
    product_name: Optional[str] = None
    quantity: Optional[float] = None
    equipment_details: Optional[str] = None
    remarks: Optional[str] = None
    assigned_operator: Optional[str] = None
    assigned_operator_name: Optional[str] = None
    status: str
    workflow_stage: Optional[str] = None  # NEW: supervisor_created, scientist_assigned, operator_assigned, completed
    scientist_assigned_to: Optional[str] = None  # NEW: scientist employee_id
    scientist_name: Optional[str] = None  # NEW: scientist name
    scientist_completed_at: Optional[datetime] = None  # NEW: when scientist completed their part
    created_by: str
    created_at: datetime
    updated_at: datetime
    equipment_items: List[POEquipmentItemResponse] = []


class PurchaseOrderListResponse(BaseModel):
    purchase_orders: List[PurchaseOrderResponse]
    total: int