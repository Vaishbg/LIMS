from pydantic import BaseModel

class RegisterRequest(BaseModel):
    """Schema for user registration"""
    name: str
    employee_id: str
    password: str
    role: str

class LoginRequest(BaseModel):
    """Schema for user login"""
    employee_id: str
    password: str

class UserResponse(BaseModel):
    """Schema for user response"""
    name: str
    employee_id: str
    role: str