from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from config.database import get_db_engine
from schemas.auth import RegisterRequest, LoginRequest
from services.auth import hash_password, verify_password

router = APIRouter(prefix="/api", tags=["Authentication"])

@router.post("/register")
def register(data: RegisterRequest):
    """Register a new user"""
    try:
        hashed_password = hash_password(data.password)
        engine = get_db_engine()

        query = text("""
            INSERT INTO employees (name, employee_id, role, password)
            VALUES (:name, :employee_id, :role, :password)
        """)

        with engine.begin() as conn:
            conn.execute(query, {
                "name": data.name,
                "employee_id": data.employee_id,
                "role": data.role,
                "password": hashed_password
            })

        return {"message": "User registered successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Registration failed: {str(e)}")

@router.post("/login")
def login(data: LoginRequest):
    """Login user"""
    try:
        engine = get_db_engine()
        query = text("""
            SELECT name, employee_id, role, password FROM employees WHERE employee_id = :employee_id
        """)

        with engine.connect() as conn:
            result = conn.execute(query, {"employee_id": data.employee_id}).fetchone()

        if not result:
            raise HTTPException(status_code=400, detail="User not found")

        stored_password = result[3]

        if not verify_password(data.password, stored_password):
            raise HTTPException(status_code=400, detail="Incorrect password")

        return {
            "message": "Login successful",
            "user": {
                "name": result[0],
                "employee_id": result[1],
                "role": result[2]
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")