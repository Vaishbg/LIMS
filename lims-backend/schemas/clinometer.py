from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class EquipmentDetail(BaseModel):
    id: int
    equipment_detail: str


class BubbleCalibrationMeasurement(BaseModel):
    leftside_scale_reading: str
    leftside_calibrated_values: str
    rightside_scale_reading: str
    rightside_calibrated_values: str


class DrumScaleCalibrationMeasurement(BaseModel):
    scale_reading: str
    calibrated_values: str


class MainScaleCalibrationMeasurement(BaseModel):
    scale_reading: str
    clockwise_calibrated_values: str
    counter_clockwise_calibrated_values: str


class ClinometerCalibrationDetails(BaseModel):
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


class ClinometerCalibrationCreate(BaseModel):
    calibration_details: ClinometerCalibrationDetails
    bubble_calibrations: List[BubbleCalibrationMeasurement]
    drum_scale_calibrations: List[DrumScaleCalibrationMeasurement]
    main_scale_calibrations: List[MainScaleCalibrationMeasurement]


class ClinometerCalibrationResponse(BaseModel):
    id: int
    po_id: int
    operator_employee_id: str
    operator_name: Optional[str]
    created_at: datetime
    ulr_number: str
    certificate_number: str
    report_issued_date: str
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
    bubble_calibrations: List[BubbleCalibrationMeasurement]
    drum_scale_calibrations: List[DrumScaleCalibrationMeasurement]
    main_scale_calibrations: List[MainScaleCalibrationMeasurement]

