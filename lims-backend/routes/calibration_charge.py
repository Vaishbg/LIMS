from fastapi import APIRouter, UploadFile, File, HTTPException, Body
import pandas as pd
import io
from sqlalchemy import text
import sys
import os
from pydantic import BaseModel
from typing import Optional

# Add parent directory to path to import database
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.database import get_db_engine

router = APIRouter( tags=["Calibration Charges"])

# Schema for adding/updating calibration charges
class CalibrationChargeRequest(BaseModel):
    sl_no: str
    particulars: str
    specifications: Optional[str] = ""
    scope: Optional[str] = ""
    charges_2020: Optional[float] = 0.0
    charges_2023: Optional[float] = 0.0
    increase: Optional[float] = 0.0
    nabl: Optional[str] = ""

@router.post("/calibration-charges/upload")
async def upload_calibration_charges(file: UploadFile = File(...)):
    """
    Upload Excel or CSV file to populate calibration charges table.
    """
    try:
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")
        
        file_extension = file.filename.split('.')[-1].lower()
        if file_extension not in ['xlsx', 'xls', 'csv']:
            raise HTTPException(
                status_code=400, 
                detail="Invalid file format. Please upload .xlsx, .xls, or .csv file"
            )
        
        contents = await file.read()
        
        try:
            if file_extension == 'csv':
                df = pd.read_csv(io.BytesIO(contents))
            else:
                df = pd.read_excel(io.BytesIO(contents))
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Error reading file: {str(e)}")
        
        print("📋 Original columns:", df.columns.tolist())
        
        df.columns = df.columns.str.strip()
        column_mapping = {
            'Sl No.': 'sl_no', 'Sl No': 'sl_no', 'sl_no': 'sl_no', 'slNo': 'sl_no',
            'Particulars': 'particulars', 'particulars': 'particulars',
            'Specifications': 'specifications', 'specifications': 'specifications',
            'Scope of Calibration': 'scope', 'Scope': 'scope', 'scope': 'scope',
            'Proposed Charges April 2020': 'charges_2020', 'charges_2020': 'charges_2020', 'charges2020': 'charges_2020',
            'Proposed Charges April 2023': 'charges_2023', 'charges_2023': 'charges_2023', 'charges2023': 'charges_2023',
            '% Increase': 'increase', 'increase': 'increase',
            'NABL Logo': 'nabl', 'NABL': 'nabl', 'nabl': 'nabl'
        }
        
        df.rename(columns=column_mapping, inplace=True)
        print("📋 Mapped columns:", df.columns.tolist())
        
        required_columns = ['sl_no', 'particulars']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise HTTPException(
                status_code=400, 
                detail=f"Missing required columns: {', '.join(missing_columns)}. Available columns: {', '.join(df.columns.tolist())}"
            )
        
        df = df.dropna(subset=['sl_no', 'particulars'], how='all')
        print(f"📊 Number of rows to process: {len(df)}")
        
        df = df.fillna({
            'specifications': '', 'scope': '',
            'charges_2020': 0.0, 'charges_2023': 0.0,
            'increase': 0.0, 'nabl': ''
        })
        
        df['charges_2020'] = pd.to_numeric(df['charges_2020'], errors='coerce').fillna(0.0)
        df['charges_2023'] = pd.to_numeric(df['charges_2023'], errors='coerce').fillna(0.0)
        df['increase'] = pd.to_numeric(df['increase'], errors='coerce').fillna(0.0)
        df['sl_no'] = df['sl_no'].astype(str).str.strip()
        
        engine = get_db_engine()
        inserted_count = 0
        updated_count = 0
        errors = []
        
        for index, row in df.iterrows():
            try:
                with engine.begin() as conn:
                    print(f"⚙️ Processing row {index + 1}: sl_no={row['sl_no']}, particulars={str(row['particulars'])[:30]}...")
                    
                    check_result = conn.execute(
                        text("SELECT id FROM calibration_charges WHERE sl_no = :sl_no"),
                        {"sl_no": row['sl_no']}
                    )
                    existing = check_result.fetchone()
                    
                    if existing:
                        conn.execute(text("""
                            UPDATE calibration_charges 
                            SET particulars = :particulars, specifications = :specifications,
                                scope = :scope, charges_2020 = :charges_2020,
                                charges_2023 = :charges_2023, increase = :increase,
                                nabl = :nabl, updated_at = CURRENT_TIMESTAMP
                            WHERE sl_no = :sl_no
                        """), {
                            "sl_no": row['sl_no'], "particulars": str(row['particulars']),
                            "specifications": str(row['specifications']), "scope": str(row['scope']),
                            "charges_2020": float(row['charges_2020']), "charges_2023": float(row['charges_2023']),
                            "increase": float(row['increase']), "nabl": str(row['nabl'])
                        })
                        updated_count += 1
                        print(f"✅ Updated row {index + 1}")
                    else:
                        conn.execute(text("""
                            INSERT INTO calibration_charges 
                            (sl_no, particulars, specifications, scope, charges_2020, charges_2023, increase, nabl)
                            VALUES (:sl_no, :particulars, :specifications, :scope, :charges_2020, :charges_2023, :increase, :nabl)
                        """), {
                            "sl_no": row['sl_no'], "particulars": str(row['particulars']),
                            "specifications": str(row['specifications']), "scope": str(row['scope']),
                            "charges_2020": float(row['charges_2020']), "charges_2023": float(row['charges_2023']),
                            "increase": float(row['increase']), "nabl": str(row['nabl'])
                        })
                        inserted_count += 1
                        print(f"✅ Inserted row {index + 1}")
            
            except Exception as e:
                error_msg = f"Row {index + 2}: {str(e)}"
                errors.append(error_msg)
                print(f"❌ Error: {error_msg}")
        
        print(f"🎉 Upload complete: {inserted_count} inserted, {updated_count} updated")
        
        return {
            "message": "File uploaded successfully",
            "inserted": inserted_count,
            "updated": updated_count,
            "total_rows": len(df),
            "errors": errors if errors else None
        }
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error processing file: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@router.get("/calibration-charges")
async def get_calibration_charges():
    """Get all calibration charges"""
    try:
        engine = get_db_engine()
        with engine.begin() as conn:
            result = conn.execute(text("SELECT * FROM calibration_charges ORDER BY sl_no"))
            rows = result.fetchall()
            columns = result.keys()
            
            charges = []
            for row in rows:
                row_dict = dict(zip(columns, row))
                charges.append({
                    "id": row_dict.get("id"),
                    "slNo": row_dict.get("sl_no"),
                    "particulars": row_dict.get("particulars"),
                    "specifications": row_dict.get("specifications"),
                    "scope": row_dict.get("scope"),
                    "charges2020": float(row_dict.get("charges_2020", 0)),
                    "charges2023": float(row_dict.get("charges_2023", 0)),
                    "increase": float(row_dict.get("increase", 0)),
                    "nabl": row_dict.get("nabl"),
                    "createdAt": str(row_dict.get("created_at", "")),
                    "updatedAt": str(row_dict.get("updated_at", ""))
                })
            
            return {"charges": charges, "total": len(charges)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching calibration charges: {str(e)}")


@router.post("/calibration-charges")
async def add_calibration_charge(data: CalibrationChargeRequest):
    """Add a new calibration charge"""
    try:
        engine = get_db_engine()
        
        # Check if sl_no already exists
        with engine.connect() as conn:
            check_result = conn.execute(
                text("SELECT id FROM calibration_charges WHERE sl_no = :sl_no"),
                {"sl_no": data.sl_no}
            )
            if check_result.fetchone():
                raise HTTPException(status_code=400, detail=f"Sl No. '{data.sl_no}' already exists")
        
        # Insert new charge
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO calibration_charges 
                (sl_no, particulars, specifications, scope, charges_2020, charges_2023, increase, nabl)
                VALUES (:sl_no, :particulars, :specifications, :scope, :charges_2020, :charges_2023, :increase, :nabl)
            """), {
                "sl_no": data.sl_no,
                "particulars": data.particulars,
                "specifications": data.specifications,
                "scope": data.scope,
                "charges_2020": data.charges_2020,
                "charges_2023": data.charges_2023,
                "increase": data.increase,
                "nabl": data.nabl
            })
        
        return {"message": "Calibration charge added successfully", "sl_no": data.sl_no}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error adding calibration charge: {str(e)}")


@router.put("/calibration-charges/{charge_id}")
async def update_calibration_charge(charge_id: int, data: CalibrationChargeRequest):
    """Update an existing calibration charge"""
    try:
        engine = get_db_engine()
        
        # Check if charge exists
        with engine.connect() as conn:
            check_result = conn.execute(
                text("SELECT id FROM calibration_charges WHERE id = :id"),
                {"id": charge_id}
            )
            if not check_result.fetchone():
                raise HTTPException(status_code=404, detail="Calibration charge not found")
        
        # Update charge
        with engine.begin() as conn:
            conn.execute(text("""
                UPDATE calibration_charges 
                SET particulars = :particulars, specifications = :specifications,
                    scope = :scope, charges_2020 = :charges_2020,
                    charges_2023 = :charges_2023, increase = :increase,
                    nabl = :nabl, updated_at = CURRENT_TIMESTAMP
                WHERE id = :id
            """), {
                "id": charge_id,
                "particulars": data.particulars,
                "specifications": data.specifications,
                "scope": data.scope,
                "charges_2020": data.charges_2020,
                "charges_2023": data.charges_2023,
                "increase": data.increase,
                "nabl": data.nabl
            })
        
        return {"message": "Calibration charge updated successfully", "id": charge_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating calibration charge: {str(e)}")


@router.delete("/calibration-charges/clear")
async def clear_calibration_charges():
    """Clear all calibration charges"""
    try:
        engine = get_db_engine()
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM calibration_charges"))
            return {"message": "All calibration charges cleared successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error clearing calibration charges: {str(e)}")


@router.delete("/calibration-charges/{charge_id}")
async def delete_calibration_charge(charge_id: int):
    """Delete a calibration charge"""
    try:
        engine = get_db_engine()
        
        # Check if charge exists
        with engine.connect() as conn:
            check_result = conn.execute(
                text("SELECT id FROM calibration_charges WHERE id = :id"),
                {"id": charge_id}
            )
            if not check_result.fetchone():
                raise HTTPException(status_code=404, detail="Calibration charge not found")
        
        # Delete charge
        with engine.begin() as conn:
            conn.execute(
                text("DELETE FROM calibration_charges WHERE id = :id"),
                {"id": charge_id}
            )
        
        return {"message": "Calibration charge deleted successfully", "id": charge_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting calibration charge: {str(e)}")