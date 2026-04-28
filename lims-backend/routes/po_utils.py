from typing import List, Set, Dict

from sqlalchemy import text


def get_operator_status(conn, po_id: int, operator_id: str) -> str:
    """Get status for a specific operator on a PO."""
    row = conn.execute(
        text("""
            SELECT status FROM operator_po_status
            WHERE po_id = :po_id AND operator_employee_id = :operator_id
        """),
        {"po_id": po_id, "operator_id": operator_id}
    ).fetchone()
    
    return row[0] if row else 'Pending'


def set_operator_status(conn, po_id: int, operator_id: str, status: str):
    """Set status for a specific operator on a PO."""
    if status == 'In Progress':
        conn.execute(
            text("""
                INSERT INTO operator_po_status (po_id, operator_employee_id, status, started_at, updated_at)
                VALUES (:po_id, :operator_id, :status, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT (po_id, operator_employee_id)
                DO UPDATE SET 
                    status = :status,
                    started_at = COALESCE(operator_po_status.started_at, CURRENT_TIMESTAMP),
                    updated_at = CURRENT_TIMESTAMP
            """),
            {"po_id": po_id, "operator_id": operator_id, "status": status}
        )
    elif status == 'Completed':
        conn.execute(
            text("""
                INSERT INTO operator_po_status (po_id, operator_employee_id, status, completed_at, updated_at)
                VALUES (:po_id, :operator_id, :status, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT (po_id, operator_employee_id)
                DO UPDATE SET 
                    status = :status,
                    completed_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
            """),
            {"po_id": po_id, "operator_id": operator_id, "status": status}
        )
    else:
        conn.execute(
            text("""
                INSERT INTO operator_po_status (po_id, operator_employee_id, status, updated_at)
                VALUES (:po_id, :operator_id, :status, CURRENT_TIMESTAMP)
                ON CONFLICT (po_id, operator_employee_id)
                DO UPDATE SET 
                    status = :status,
                    updated_at = CURRENT_TIMESTAMP
            """),
            {"po_id": po_id, "operator_id": operator_id, "status": status}
        )


def get_all_operator_statuses(conn, po_id: int) -> Dict[str, str]:
    """Get status for all operators on a PO."""
    rows = conn.execute(
        text("""
            SELECT operator_employee_id, status
            FROM operator_po_status
            WHERE po_id = :po_id
        """),
        {"po_id": po_id}
    ).fetchall()
    
    return {row[0]: row[1] for row in rows}


def get_completed_operator_ids(conn, po_id: int) -> Set[str]:
    """Return set of operator IDs who have completed calibrations (auto or clinometer)."""
    completed_ids: Set[str] = set()

    # Check autocollimator_basic_info
    auto_rows = conn.execute(
        text("""
            SELECT DISTINCT operator_employee_id
            FROM autocollimator_basic_info
            WHERE po_id = :po_id AND operator_employee_id IS NOT NULL
        """),
        {"po_id": po_id}
    ).fetchall()

    # Check clinometer_calibrations
    clin_rows = conn.execute(
        text("""
            SELECT DISTINCT operator_employee_id
            FROM clinometer_calibrations
            WHERE po_id = :po_id AND operator_employee_id IS NOT NULL
        """),
        {"po_id": po_id}
    ).fetchall()

    for row in auto_rows + clin_rows:
        if row[0]:
            completed_ids.add(row[0])

    return completed_ids


def get_in_progress_operator_ids(conn, po_id: int) -> Set[str]:
    """Return set of operator IDs who have started but not completed."""
    rows = conn.execute(
        text("""
            SELECT operator_employee_id
            FROM operator_po_status
            WHERE po_id = :po_id AND status = 'In Progress'
        """),
        {"po_id": po_id}
    ).fetchall()
    
    return {row[0] for row in rows}


def calculate_po_status(assigned_operator_ids: List[str], completed_operator_ids: Set[str], in_progress_operator_ids: Set[str] = None) -> str:
    """Determine PO status from assigned/completed/in-progress operator sets.
    
    Logic:
    - Completed: ALL assigned operators have completed
    - In Progress: At least one operator has started (in-progress or completed)
    - Pending: No operators have started
    """
    assigned_ids = [op.strip() for op in assigned_operator_ids if op.strip()]
    if not assigned_ids:
        return 'Pending'

    # If all assigned operators have completed, PO is completed
    if all(op in completed_operator_ids for op in assigned_ids):
        return 'Completed'

    # If any operator has started (in-progress or completed), PO is in-progress
    if in_progress_operator_ids:
        if any(op in in_progress_operator_ids or op in completed_operator_ids for op in assigned_ids):
            return 'In Progress'
    elif completed_operator_ids:
        # If any operator has completed, PO is in-progress
        return 'In Progress'

    return 'Pending'

