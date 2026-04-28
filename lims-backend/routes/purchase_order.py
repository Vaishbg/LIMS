from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from config.database import get_db_engine
from schemas.purchase_order import (
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    PurchaseOrderListResponse,
    POEquipmentItemResponse,
)
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

from routes.po_utils import (
    get_completed_operator_ids, 
    calculate_po_status, 
    set_operator_status,
    get_in_progress_operator_ids,
    get_operator_status
)

router = APIRouter(prefix="/api/purchase-orders", tags=["Purchase Orders"])
engine = get_db_engine()


# ========================================
# NEW SCHEMAS FOR SCIENTIST WORKFLOW
# ========================================

class SupervisorPOCreate(BaseModel):
    """Supervisor creates minimal PO - only basic info"""
    po_number: str
    product_name: str
    customer_details: str

class ScientistPOUpdate(BaseModel):
    """Scientist completes PO with equipment details and operator assignment"""
    quantity: Optional[float] = None
    equipment_details: Optional[str] = None
    remarks: Optional[str] = None
    assigned_operator: Optional[str] = None  # comma-separated operator IDs
    equipment_items: Optional[List] = None


# ========================================
# UTILITY FUNCTIONS
# ========================================

def _resolve_operator_names(conn, operator_ids: Optional[str]) -> str:
    """Return comma-separated operator names for the provided operator IDs string."""
    if not operator_ids:
        return ""

    ids = [op.strip() for op in operator_ids.split(",") if op.strip()]
    if not ids:
        return ""

    params = {f"op_{idx}": op for idx, op in enumerate(ids)}
    placeholders = ", ".join(f":op_{idx}" for idx in range(len(ids)))

    rows = conn.execute(
        text(f"""
            SELECT employee_id, name
            FROM employees
            WHERE employee_id IN ({placeholders})
        """),
        params
    ).fetchall()

    name_map = {row[0]: row[1] for row in rows}
    resolved = [name_map.get(op_id, op_id) for op_id in ids]
    return ",".join(resolved)


def _build_po_response(conn, row, equipment_items: List[POEquipmentItemResponse]) -> PurchaseOrderResponse:
    operator_names = _resolve_operator_names(conn, row.get("assigned_operator"))
    
    # Get scientist name if assigned
    scientist_name = None
    if row.get("scientist_assigned_to"):
        scientist_row = conn.execute(
            text("SELECT name FROM employees WHERE employee_id = :emp_id"),
            {"emp_id": row["scientist_assigned_to"]}
        ).fetchone()
        if scientist_row:
            scientist_name = scientist_row[0]
    
    return PurchaseOrderResponse(
        id=row["id"],
        po_number=row["po_number"],
        customer_details=row["customer_details"],
        product_name=row.get("product_name"),
        quantity=row.get("quantity"),
        equipment_details=row.get("equipment_details"),
        remarks=row.get("remarks"),
        assigned_operator=row.get("assigned_operator"),
        assigned_operator_name=operator_names,
        status=row.get("status", "Pending"),
        workflow_stage=row.get("workflow_stage", "supervisor_created"),
        scientist_assigned_to=row.get("scientist_assigned_to"),
        scientist_name=scientist_name,
        scientist_completed_at=row.get("scientist_completed_at"),
        created_by=row.get("created_by", "SUPERVISOR"),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
        equipment_items=equipment_items
    )


# ========================================
# SUPERVISOR ENDPOINTS
# ========================================

@router.post("/supervisor/create", response_model=PurchaseOrderResponse)
def supervisor_create_po(po: SupervisorPOCreate):
    """
    SUPERVISOR creates minimal PO with only:
    - po_number
    - product_name  
    - customer_details
    
    This PO goes to scientist for completion.
    workflow_stage: 'supervisor_created'
    """
    try:
        with engine.begin() as conn:
            # Check if PO number already exists
            existing = conn.execute(
                text("SELECT id FROM purchase_orders WHERE po_number = :po_number"),
                {"po_number": po.po_number}
            ).fetchone()
            
            if existing:
                raise HTTPException(400, f"PO number '{po.po_number}' already exists.")
            
            # Insert minimal PO
            # Note: assigned_operator is NULL initially, will be set by scientist
            insert_po = text("""
                INSERT INTO purchase_orders (
                    po_number, customer_details, product_name,
                    created_by, status, workflow_stage, assigned_operator
                ) VALUES (
                    :po_number, :customer_details, :product_name,
                    'SUPERVISOR', 'Pending', 'supervisor_created', NULL
                )
                RETURNING id, po_number, customer_details, product_name, quantity,
                          equipment_details, remarks, assigned_operator, status,
                          workflow_stage, scientist_assigned_to, scientist_completed_at,
                          created_by, created_at, updated_at
            """)

            result = conn.execute(
                insert_po,
                {
                    "po_number": po.po_number,
                    "customer_details": po.customer_details,
                    "product_name": po.product_name
                }
            ).mappings().fetchone()

            return _build_po_response(conn, result, [])

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"Error creating PO: {error_details}")  # Log for debugging
        raise HTTPException(500, f"Failed to create purchase order: {str(e)}")


@router.get("/supervisor/po-list", response_model=PurchaseOrderListResponse)
def supervisor_get_po_list():
    """
    Get all POs created by supervisor (workflow_stage can be any)
    Shows what supervisor created and can track progress
    """
    try:
        with engine.begin() as conn:
            results = conn.execute(text("""
                SELECT id, po_number, customer_details, product_name, quantity,
                       equipment_details, remarks, assigned_operator, status,
                       workflow_stage, scientist_assigned_to, scientist_completed_at,
                       created_by, created_at, updated_at
                FROM purchase_orders
                WHERE created_by = 'SUPERVISOR'
                ORDER BY created_at DESC
            """)).mappings().fetchall()

            purchase_orders = []
            for row in results:
                items = conn.execute(
                    text("""
                        SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                        FROM po_equipment_items
                        WHERE po_id = :po_id
                    """),
                    {"po_id": row["id"]}
                ).fetchall()

                equipment_items = [
                    POEquipmentItemResponse(
                        id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                        quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                        created_at=i[8]
                    )
                    for i in items
                ]

                purchase_orders.append(_build_po_response(conn, row, equipment_items))

            return PurchaseOrderListResponse(
                purchase_orders=purchase_orders,
                total=len(purchase_orders)
            )

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch purchase orders: {str(e)}")


# ========================================
# SCIENTIST ENDPOINTS
# ========================================

@router.get("/scientist/pending-pos", response_model=PurchaseOrderListResponse)
def scientist_get_pending_pos():
    """
    Get POs that are in 'supervisor_created' stage - need scientist to complete
    """
    try:
        with engine.begin() as conn:
            results = conn.execute(text("""
                SELECT id, po_number, customer_details, product_name, quantity,
                       equipment_details, remarks, assigned_operator, status,
                       workflow_stage, scientist_assigned_to, scientist_completed_at,
                       created_by, created_at, updated_at
                FROM purchase_orders
                WHERE workflow_stage = 'supervisor_created'
                ORDER BY created_at DESC
            """)).mappings().fetchall()

            purchase_orders = []
            for row in results:
                items = conn.execute(
                    text("""
                        SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                        FROM po_equipment_items
                        WHERE po_id = :po_id
                    """),
                    {"po_id": row["id"]}
                ).fetchall()

                equipment_items = [
                    POEquipmentItemResponse(
                        id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                        quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                        created_at=i[8]
                    )
                    for i in items
                ]

                purchase_orders.append(_build_po_response(conn, row, equipment_items))

            return PurchaseOrderListResponse(
                purchase_orders=purchase_orders,
                total=len(purchase_orders)
            )

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch pending POs: {str(e)}")


@router.get("/scientist/my-pos", response_model=PurchaseOrderListResponse)
def scientist_get_my_pos(scientist_id: str = Query(..., description="Scientist employee ID")):
    """
    Get all POs assigned to this scientist (both pending and completed by scientist)
    """
    try:
        with engine.begin() as conn:
            results = conn.execute(text("""
                SELECT id, po_number, customer_details, product_name, quantity,
                       equipment_details, remarks, assigned_operator, status,
                       workflow_stage, scientist_assigned_to, scientist_completed_at,
                       created_by, created_at, updated_at
                FROM purchase_orders
                WHERE scientist_assigned_to = :scientist_id
                   OR (workflow_stage IN ('supervisor_created', 'scientist_assigned'))
                ORDER BY created_at DESC
            """), {"scientist_id": scientist_id}).mappings().fetchall()

            purchase_orders = []
            for row in results:
                items = conn.execute(
                    text("""
                        SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                        FROM po_equipment_items
                        WHERE po_id = :po_id
                    """),
                    {"po_id": row["id"]}
                ).fetchall()

                equipment_items = [
                    POEquipmentItemResponse(
                        id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                        quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                        created_at=i[8]
                    )
                    for i in items
                ]

                purchase_orders.append(_build_po_response(conn, row, equipment_items))

            return PurchaseOrderListResponse(
                purchase_orders=purchase_orders,
                total=len(purchase_orders)
            )

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch scientist POs: {str(e)}")


@router.put("/scientist/{po_id}/complete", response_model=PurchaseOrderResponse)
def scientist_complete_po(
    po_id: int,
    scientist_id: str = Query(..., description="Scientist employee ID"),
    po_update: ScientistPOUpdate = None
):
    """
    SCIENTIST completes the PO by:
    - Adding equipment details
    - Assigning operators
    - Adding quantity, remarks
    
    After this, workflow_stage becomes 'operator_assigned' and operators get tasks
    """
    try:
        with engine.begin() as conn:
            # Verify PO exists and is in correct stage
            po_row = conn.execute(
                text("""
                    SELECT id, po_number, workflow_stage
                    FROM purchase_orders
                    WHERE id = :po_id
                """),
                {"po_id": po_id}
            ).mappings().fetchone()
            
            if not po_row:
                raise HTTPException(404, "Purchase order not found")
            
            if po_row["workflow_stage"] not in ['supervisor_created', 'scientist_assigned']:
                raise HTTPException(400, f"PO is in stage '{po_row['workflow_stage']}', cannot be edited by scientist")
            
            # Update PO with scientist's data
            update_query = text("""
                UPDATE purchase_orders
                SET quantity = :quantity,
                    equipment_details = :equipment_details,
                    remarks = :remarks,
                    assigned_operator = :assigned_operator,
                    scientist_assigned_to = :scientist_id,
                    workflow_stage = 'operator_assigned',
                    scientist_completed_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = :po_id
                RETURNING id, po_number, customer_details, product_name, quantity,
                          equipment_details, remarks, assigned_operator, status,
                          workflow_stage, scientist_assigned_to, scientist_completed_at,
                          created_by, created_at, updated_at
            """)
            
            result = conn.execute(
                update_query,
                {
                    "po_id": po_id,
                    "quantity": po_update.quantity if po_update else None,
                    "equipment_details": po_update.equipment_details if po_update else None,
                    "remarks": po_update.remarks if po_update else None,
                    "assigned_operator": po_update.assigned_operator if po_update else None,
                    "scientist_id": scientist_id
                }
            ).mappings().fetchone()

            # Handle equipment items if provided
            equipment_items = []
            if po_update and po_update.equipment_items:
                # Delete existing items
                conn.execute(
                    text("DELETE FROM po_equipment_items WHERE po_id = :po_id"),
                    {"po_id": po_id}
                )
                
                # Insert new items
                for item in po_update.equipment_items:
                    insert_item = text("""
                        INSERT INTO po_equipment_items (
                            po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators
                        )
                        VALUES (
                            :po_id, :equipment_name, :specification, :quantity, :unit, :remarks, :assigned_operators
                        )
                        RETURNING id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                    """)

                    item_result = conn.execute(
                        insert_item,
                        {
                            "po_id": po_id,
                            "equipment_name": item.get("equipment_name"),
                            "specification": item.get("specification"),
                            "quantity": item.get("quantity"),
                            "unit": item.get("unit", "Nos"),
                            "remarks": item.get("remarks"),
                            "assigned_operators": item.get("assigned_operators")
                        }
                    ).fetchone()

                    equipment_items.append(
                        POEquipmentItemResponse(
                            id=item_result[0], po_id=item_result[1], equipment_name=item_result[2],
                            specification=item_result[3], quantity=item_result[4], unit=item_result[5],
                            remarks=item_result[6], assigned_operators=item_result[7], created_at=item_result[8]
                        )
                    )
            else:
                # Fetch existing items if no update provided
                items = conn.execute(
                    text("""
                        SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                        FROM po_equipment_items
                        WHERE po_id = :po_id
                    """),
                    {"po_id": po_id}
                ).fetchall()

                equipment_items = [
                    POEquipmentItemResponse(
                        id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                        quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                        created_at=i[8]
                    )
                    for i in items
                ]

            return _build_po_response(conn, result, equipment_items)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to complete PO: {str(e)}")


# ========================================
# OPERATOR ENDPOINTS (mostly unchanged but filtered)
# ========================================

@router.get("/operator/my-pos", response_model=PurchaseOrderListResponse)
def operator_get_my_pos(operator_id: str = Query(..., description="Operator employee ID")):
    """
    Get all POs assigned to this operator (workflow_stage = 'operator_assigned' or later)
    """
    try:
        with engine.begin() as conn:
            results = conn.execute(text("""
                SELECT id, po_number, customer_details, product_name, quantity,
                       equipment_details, remarks, assigned_operator, status,
                       workflow_stage, scientist_assigned_to, scientist_completed_at,
                       created_by, created_at, updated_at
                FROM purchase_orders
                WHERE assigned_operator LIKE :operator_pattern
                  AND workflow_stage IN ('operator_assigned', 'completed')
                ORDER BY created_at DESC
            """), {"operator_pattern": f"%{operator_id}%"}).mappings().fetchall()

            purchase_orders = []
            for row in results:
                # Verify operator is actually assigned (not just substring match)
                assigned_ops = [op.strip() for op in (row["assigned_operator"] or "").split(",")]
                if operator_id not in assigned_ops:
                    continue

                items = conn.execute(
                    text("""
                        SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                        FROM po_equipment_items
                        WHERE po_id = :po_id
                    """),
                    {"po_id": row["id"]}
                ).fetchall()

                equipment_items = [
                    POEquipmentItemResponse(
                        id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                        quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                        created_at=i[8]
                    )
                    for i in items
                ]

                purchase_orders.append(_build_po_response(conn, row, equipment_items))

            return PurchaseOrderListResponse(
                purchase_orders=purchase_orders,
                total=len(purchase_orders)
            )

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch operator POs: {str(e)}")


# ========================================
# GENERIC/SHARED ENDPOINTS
# ========================================

@router.get("", response_model=PurchaseOrderListResponse)
def get_all_purchase_orders():
    """Get all purchase orders (admin view)"""
    try:
        with engine.begin() as conn:
            results = conn.execute(text("""
                SELECT id, po_number, customer_details, product_name, quantity,
                       equipment_details, remarks, assigned_operator, status,
                       workflow_stage, scientist_assigned_to, scientist_completed_at,
                       created_by, created_at, updated_at
                FROM purchase_orders
                ORDER BY created_at DESC
            """)).mappings().fetchall()

            purchase_orders = []
            for row in results:
                items = conn.execute(
                    text("""
                        SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                        FROM po_equipment_items
                        WHERE po_id = :po_id
                    """),
                    {"po_id": row["id"]}
                ).fetchall()

                equipment_items = [
                    POEquipmentItemResponse(
                        id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                        quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                        created_at=i[8]
                    )
                    for i in items
                ]

                purchase_orders.append(_build_po_response(conn, row, equipment_items))

            return PurchaseOrderListResponse(
                purchase_orders=purchase_orders,
                total=len(purchase_orders)
            )

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch purchase orders: {str(e)}")


@router.get("/by-number/{po_number}", response_model=PurchaseOrderListResponse)
def get_purchase_orders_by_number(po_number: str):
    """Get purchase order by PO number"""
    try:
        with engine.begin() as conn:
            results = conn.execute(
                text("""
                    SELECT id, po_number, customer_details, product_name, quantity,
                           equipment_details, remarks, assigned_operator, status,
                           workflow_stage, scientist_assigned_to, scientist_completed_at,
                           created_by, created_at, updated_at
                    FROM purchase_orders
                    WHERE po_number = :po_number
                    ORDER BY created_at DESC
                """),
                {"po_number": po_number}
            ).mappings().fetchall()

            purchase_orders = []
            for row in results:
                items = conn.execute(
                    text("""
                        SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                        FROM po_equipment_items
                        WHERE po_id = :po_id
                    """),
                    {"po_id": row["id"]}
                ).fetchall()

                equipment_items = [
                    POEquipmentItemResponse(
                        id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                        quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                        created_at=i[8]
                    )
                    for i in items
                ]

                purchase_orders.append(_build_po_response(conn, row, equipment_items))

            return PurchaseOrderListResponse(
                purchase_orders=purchase_orders,
                total=len(purchase_orders)
            )

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch purchase orders: {str(e)}")


@router.get("/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(po_id: int):
    """Get single purchase order by ID"""
    try:
        with engine.begin() as conn:
            row = conn.execute(
                text("""
                    SELECT id, po_number, customer_details, product_name, quantity,
                           equipment_details, remarks, assigned_operator, status,
                           workflow_stage, scientist_assigned_to, scientist_completed_at,
                           created_by, created_at, updated_at
                    FROM purchase_orders
                    WHERE id = :po_id
                """),
                {"po_id": po_id}
            ).mappings().fetchone()

            if not row:
                raise HTTPException(404, "Purchase order not found")

            items = conn.execute(
                text("""
                    SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                    FROM po_equipment_items
                    WHERE po_id = :po_id
                """),
                {"po_id": po_id}
            ).fetchall()

            equipment_items = [
                POEquipmentItemResponse(
                    id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                    quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                    created_at=i[8]
                )
                for i in items
            ]

            return _build_po_response(conn, row, equipment_items)

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch purchase order: {str(e)}")


@router.put("/{po_id}/status", response_model=PurchaseOrderResponse)
def update_po_status(
    po_id: int, 
    status: str = Query(..., description="Status to set"),
    operator_id: Optional[str] = Query(None, description="Operator ID")
):
    """Update PO status (handles operator completion tracking)"""
    try:
        with engine.begin() as conn:
            po_row = conn.execute(
                text("""
                    SELECT id, assigned_operator, workflow_stage
                    FROM purchase_orders WHERE id = :po_id
                """),
                {"po_id": po_id}
            ).mappings().fetchone()
            
            if not po_row:
                raise HTTPException(404, "Purchase order not found")
            
            assigned_operators = []
            if po_row["assigned_operator"]:
                assigned_operators = [op.strip() for op in po_row["assigned_operator"].split(",") if op.strip()]
            
            if operator_id:
                set_operator_status(conn, po_id, operator_id, status)
            
            completed_ids = get_completed_operator_ids(conn, po_id)
            in_progress_ids = get_in_progress_operator_ids(conn, po_id)
            computed_status = calculate_po_status(assigned_operators, completed_ids, in_progress_ids)
            
            # Update workflow_stage to 'completed' if all operators done
            new_workflow_stage = po_row["workflow_stage"]
            if computed_status == "Completed" and po_row["workflow_stage"] == "operator_assigned":
                new_workflow_stage = "completed"
            
            row = conn.execute(
                text("""
                    UPDATE purchase_orders
                    SET status = :status, 
                        workflow_stage = :workflow_stage,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :po_id
                    RETURNING id, po_number, customer_details, product_name, quantity,
                              equipment_details, remarks, assigned_operator, status,
                              workflow_stage, scientist_assigned_to, scientist_completed_at,
                              created_by, created_at, updated_at
                """),
                {"po_id": po_id, "status": computed_status, "workflow_stage": new_workflow_stage}
            ).mappings().fetchone()

            items = conn.execute(
                text("""
                    SELECT id, po_id, equipment_name, specification, quantity, unit, remarks, assigned_operators, created_at
                    FROM po_equipment_items
                    WHERE po_id = :po_id
                """),
                {"po_id": po_id}
            ).fetchall()

            equipment_items = [
                POEquipmentItemResponse(
                    id=i[0], po_id=i[1], equipment_name=i[2], specification=i[3],
                    quantity=i[4], unit=i[5], remarks=i[6], assigned_operators=i[7],
                    created_at=i[8]
                )
                for i in items
            ]

            return _build_po_response(conn, row, equipment_items)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to update status: {str(e)}")


@router.delete("/{po_id}")
def delete_purchase_order(po_id: int):
    """Delete purchase order"""
    try:
        with engine.begin() as conn:
            result = conn.execute(
                text("DELETE FROM purchase_orders WHERE id = :po_id"),
                {"po_id": po_id}
            )

            if result.rowcount == 0:
                raise HTTPException(404, "Purchase order not found")

            return {"message": "Purchase order deleted successfully"}

    except Exception as e:
        raise HTTPException(500, f"Failed to delete purchase order: {str(e)}")


@router.get("/operators/list")
def get_operator_list():
    """Get list of all operators"""
    try:
        with engine.begin() as conn:
            result = conn.execute(text("""
                SELECT id, name, employee_id
                FROM employees
                WHERE role = 'operator'
                ORDER BY name ASC
            """))

            operators = [
                {"id": r[0], "name": r[1], "employee_id": r[2]}
                for r in result.fetchall()
            ]

            return {"operators": operators}

    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/scientists/list")
def get_scientist_list():
    """Get list of all scientists"""
    try:
        with engine.begin() as conn:
            result = conn.execute(text("""
                SELECT id, name, employee_id
                FROM employees
                WHERE role = 'scientist'
                ORDER BY name ASC
            """))

            scientists = [
                {"id": r[0], "name": r[1], "employee_id": r[2]}
                for r in result.fetchall()
            ]

            return {"scientists": scientists}

    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/{po_id}/operator-status")
def get_operator_status_for_po(po_id: int, operator_id: str = Query(...)):
    """Get operator status for PO"""
    try:
        with engine.begin() as conn:
            po_row = conn.execute(
                text("""
                    SELECT id, po_number, assigned_operator
                    FROM purchase_orders
                    WHERE id = :po_id
                """),
                {"po_id": po_id}
            ).mappings().fetchone()
            
            if not po_row:
                raise HTTPException(404, "Purchase order not found")
            
            assigned_operators = []
            if po_row["assigned_operator"]:
                assigned_operators = [op.strip() for op in po_row["assigned_operator"].split(",") if op.strip()]
            
            if operator_id not in assigned_operators:
                raise HTTPException(400, "Operator not assigned to this PO")
            
            operator_status = get_operator_status(conn, po_id, operator_id)
            
            return {
                "po_id": po_id,
                "po_number": po_row["po_number"],
                "operator_id": operator_id,
                "status": operator_status
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to get operator status: {str(e)}")


@router.get("/{po_id}/operator-details")
def get_po_operator_details(po_id: int):
    """Get detailed operator info for PO"""
    try:
        with engine.begin() as conn:
            po_row = conn.execute(
                text("""
                    SELECT id, po_number, assigned_operator, status, workflow_stage
                    FROM purchase_orders
                    WHERE id = :po_id
                """),
                {"po_id": po_id}
            ).mappings().fetchone()
            
            if not po_row:
                raise HTTPException(404, "Purchase order not found")
            
            po_number = po_row["po_number"]
            assigned_operators = [op.strip() for op in po_row["assigned_operator"].split(",")] if po_row["assigned_operator"] else []
            po_status = po_row["status"]

            name_map = {}
            if assigned_operators:
                params = {f"op_{idx}": op_id for idx, op_id in enumerate(assigned_operators)}
                placeholders = ", ".join(f":op_{idx}" for idx in range(len(assigned_operators)))
                rows = conn.execute(
                    text(f"""
                        SELECT employee_id, name
                        FROM employees
                        WHERE employee_id IN ({placeholders})
                    """),
                    params
                ).fetchall()
                name_map = {row[0]: row[1] for row in rows}
            
            calibration_map = {}
            
            auto_rows = conn.execute(
                text("""
                    SELECT id, operator_employee_id, operator_name, created_at
                    FROM autocollimator_basic_info
                    WHERE po_id = :po_id
                    ORDER BY created_at DESC
                """),
                {"po_id": po_id}
            ).fetchall()
            
            for cal in auto_rows:
                op_id = cal[1]
                if op_id and op_id not in calibration_map:
                    calibration_map[op_id] = {
                        "calibration_id": cal[0],
                        "operator_name": cal[2],
                        "completed_at": cal[3].isoformat() if cal[3] else None,
                        "calibration_type": "autocollimator"
                    }
            
            clin_rows = conn.execute(
                text("""
                    SELECT id, operator_employee_id, operator_name, created_at
                    FROM clinometer_calibrations
                    WHERE po_id = :po_id
                    ORDER BY created_at DESC
                """),
                {"po_id": po_id}
            ).fetchall()
            
            for cal in clin_rows:
                op_id = cal[1]
                if op_id and op_id not in calibration_map:
                    calibration_map[op_id] = {
                        "calibration_id": cal[0],
                        "operator_name": cal[2],
                        "completed_at": cal[3].isoformat() if cal[3] else None,
                        "calibration_type": "clinometer"
                    }

            completed_ids = get_completed_operator_ids(conn, po_id)
            
            operator_details = []
            for op_id in assigned_operators:
                op_id = op_id.strip()
                op_name = name_map.get(op_id, op_id)
                
                has_calibration = op_id in calibration_map
                cal_info = calibration_map.get(op_id)
                
                operator_details.append({
                    "operator_id": op_id,
                    "operator_name": op_name,
                    "status": get_operator_status(conn, po_id, op_id),
                    "calibration_id": cal_info["calibration_id"] if cal_info else None,
                    "completed_at": cal_info["completed_at"] if cal_info else None,
                    "calibration_type": cal_info["calibration_type"] if cal_info else None
                })
            
            return {
                "po_id": po_id,
                "po_number": po_number,
                "overall_status": po_status,
                "workflow_stage": po_row["workflow_stage"],
                "total_operators": len(assigned_operators),
                "completed_count": len(completed_ids),
                "operator_details": operator_details
            }
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to get operator details: {str(e)}")


@router.post("/{po_id}/recalculate-status")
def recalculate_po_status(po_id: int):
    """Recalculate PO status based on operator completion"""
    try:
        with engine.begin() as conn:
            po_data = conn.execute(
                text("""
                    SELECT id, po_number, assigned_operator, status, workflow_stage
                    FROM purchase_orders 
                    WHERE id = :po_id
                """),
                {"po_id": po_id}
            ).mappings().fetchone()
            
            if not po_data:
                raise HTTPException(404, "Purchase order not found")
            
            assigned_operators = []
            if po_data["assigned_operator"]:
                assigned_operators = [op.strip() for op in po_data["assigned_operator"].split(",") if op.strip()]
            
            completed_ids = get_completed_operator_ids(conn, po_id)
            in_progress_ids = get_in_progress_operator_ids(conn, po_id)
            total_operators = len(assigned_operators)
            
            new_status = calculate_po_status(assigned_operators, completed_ids, in_progress_ids)
            
            new_workflow_stage = po_data["workflow_stage"]
            if new_status == "Completed" and po_data["workflow_stage"] == "operator_assigned":
                new_workflow_stage = "completed"
            
            if new_status != po_data["status"] or new_workflow_stage != po_data["workflow_stage"]:
                conn.execute(
                    text("""
                        UPDATE purchase_orders
                        SET status = :status, 
                            workflow_stage = :workflow_stage,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = :po_id
                    """),
                    {"po_id": po_id, "status": new_status, "workflow_stage": new_workflow_stage}
                )
            
            return {
                "po_id": po_id,
                "po_number": po_data["po_number"],
                "previous_status": po_data["status"],
                "new_status": new_status,
                "previous_workflow_stage": po_data["workflow_stage"],
                "new_workflow_stage": new_workflow_stage,
                "total_operators": total_operators,
                "completed_count": len(completed_ids),
                "status_changed": new_status != po_data["status"]
            }
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to recalculate status: {str(e)}")


@router.get("/stats/summary")
def get_po_statistics():
    """Get purchase order statistics"""
    try:
        with engine.begin() as conn:
            total = conn.execute(
                text("SELECT COUNT(*) FROM purchase_orders")
            ).fetchone()[0]

            pending = conn.execute(
                text("SELECT COUNT(*) FROM purchase_orders WHERE status = 'Pending'")
            ).fetchone()[0]

            in_progress = conn.execute(
                text("SELECT COUNT(*) FROM purchase_orders WHERE status = 'In Progress'")
            ).fetchone()[0]

            completed = conn.execute(
                text("SELECT COUNT(*) FROM purchase_orders WHERE status = 'Completed'")
            ).fetchone()[0]

            unique_po_numbers = conn.execute(
                text("SELECT COUNT(DISTINCT po_number) FROM purchase_orders")
            ).fetchone()[0]
            
            supervisor_created = conn.execute(
                text("SELECT COUNT(*) FROM purchase_orders WHERE workflow_stage = 'supervisor_created'")
            ).fetchone()[0]
            
            scientist_assigned = conn.execute(
                text("SELECT COUNT(*) FROM purchase_orders WHERE workflow_stage = 'scientist_assigned'")
            ).fetchone()[0]
            
            operator_assigned = conn.execute(
                text("SELECT COUNT(*) FROM purchase_orders WHERE workflow_stage = 'operator_assigned'")
            ).fetchone()[0]

            return {
                "total": total,
                "pending": pending,
                "in_progress": in_progress,
                "completed": completed,
                "unique_po_numbers": unique_po_numbers,
                "by_workflow_stage": {
                    "supervisor_created": supervisor_created,
                    "scientist_assigned": scientist_assigned,
                    "operator_assigned": operator_assigned,
                    "completed": completed
                }
            }

    except Exception as e:
        raise HTTPException(500, str(e))