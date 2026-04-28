from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class EquipmentDetail(BaseModel):
    id: int
    equipment_detail: str


class AutocollimatorMeasurement(BaseModel):
    nominal_angle: str
    positive_direction: str
    negative_direction: str


class AutocollimatorCalibrationDetails(BaseModel):
    ulr_number: str
    certificate_number: str
    report_issued_date: str
    customer_details: Optional[str] = None
    item_description: str
    identification_number: str
    serial_number: str
    dc_number: str
    dc_number_dated: str
    po_number: str
    po_number_dated: str
    calibration_date: str
    calibration_place: str
    reference_document_is: str
    reference_document_wp: str
    temperature: str
    uncertainty: str
    equipment_details: List[str]


class AutocollimatorCalibrationCreate(BaseModel):
    calibration_details: AutocollimatorCalibrationDetails
    x_axis_calibrations: List[AutocollimatorMeasurement]
    y_axis_calibrations: List[AutocollimatorMeasurement]


class AutocollimatorCalibrationResponse(BaseModel):
    id: int
    po_id: int
    operator_employee_id: str
    operator_name: Optional[str]
    created_by: Optional[str]
    created_at: datetime
    ulr_number: str
    certificate_number: str
    report_issued_date: str  # Fixed typo: was 'strf', now 'str'
    customer_details: Optional[str]
    item_description: str
    identification_number: str
    serial_number: str
    dc_number: str
    dc_number_dated: str
    po_number: str
    po_number_dated: str
    calibration_date: str
    calibration_place: str
    reference_document_is: str
    reference_document_wp: str
    temperature: str
    uncertainty: str
    equipment_details: List[EquipmentDetail]
    x_axis_calibrations: List[AutocollimatorMeasurement]
    y_axis_calibrations: List[AutocollimatorMeasurement]