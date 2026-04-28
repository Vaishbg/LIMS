from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config.database import init_db
from routes import auth, quotation, calibration_charge, ppm_quotation, purchase_order, autocollimator, clinometer , approval

# Create FastAPI app
app = FastAPI(
    title="LIMS API",
    description="Laboratory Information Management System API",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(quotation.router)
app.include_router(calibration_charge.router)
app.include_router(ppm_quotation.router)
app.include_router(purchase_order.router)
app.include_router(autocollimator.router)
app.include_router(clinometer.router)
app.include_router(approval.router)




@app.on_event("startup")
def startup_event():
    """Initialize database on startup"""
    init_db()
    print("🚀 LIMS API Server Started Successfully")
    print("📚 API Documentation: http://localhost:8000/docs")

@app.get("/")
def root():
    """Root endpoint"""
    return {
        "message": "LIMS API Server",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs"
    }

@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)