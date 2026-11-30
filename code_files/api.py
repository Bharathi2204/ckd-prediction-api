from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from database import SessionLocal
from models import Patient, PredictionRecord
from schemas import (
    PatientCreate,
    PatientResponse,
    PatientUpdate,
    PredictionCreate,
    PredictionResponse,
    PredictionHistoryResponse
)
import joblib
import pandas as pd
from pathlib import Path



app = FastAPI(title="CKD Patient Management API")



# Load trained CKD model
MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "models"
    / "ckd_median_mode_svm_pipeline.joblib"
)

model = joblib.load(MODEL_PATH)


# Database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Patient registration
@app.post(
    "/patients/",
    response_model=PatientResponse,
    status_code=201
)
def create_patient(
    patient: PatientCreate,
    db: Session = Depends(get_db)
):
    new_patient = Patient(**patient.model_dump())

    db.add(new_patient)
    db.commit()
    db.refresh(new_patient)

    return new_patient


# Get all registered patients
@app.get(
    "/patients/",
    response_model=list[PatientResponse]
)
def get_all_patients(
    db: Session = Depends(get_db)
):
    patients = db.query(Patient).all()
    return patients

# Get patient by ID
@app.get(
    "/patients/{patient_id}",
    response_model=PatientResponse
)
def get_patient_by_id(
    patient_id: int,
    db: Session = Depends(get_db)
):
    patient = db.query(Patient).filter(
        Patient.patient_id == patient_id
    ).first()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    return patient


# Update patient details
@app.put(
    "/patients/{patient_id}",
    response_model=PatientResponse
)
def update_patient(
    patient_id: int,
    patient_data: PatientUpdate,
    db: Session = Depends(get_db)
):
    patient = db.query(Patient).filter(
        Patient.patient_id == patient_id
    ).first()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    for key, value in patient_data.model_dump().items():
        setattr(patient, key, value)

    db.commit()
    db.refresh(patient)

    return patient


# Delete patient
@app.delete("/patients/{patient_id}")
def delete_patient(
    patient_id: int,
    db: Session = Depends(get_db)
):
    patient = db.query(Patient).filter(
        Patient.patient_id == patient_id
    ).first()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    prediction = db.query(PredictionRecord).filter(
        PredictionRecord.patient_id == patient_id
    ).first()

    if prediction:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete patient with prediction history"
        )

    db.delete(patient)
    db.commit()

    return {"message": "Patient deleted successfully"}



# CKD Prediction and Save Record
@app.post(
    "/predictions/",
    response_model=PredictionResponse,
    status_code=201
)
def create_prediction(
    prediction_data: PredictionCreate,
    db: Session = Depends(get_db)
):
    # Check whether patient exists
    patient = db.query(Patient).filter(
        Patient.patient_id == prediction_data.patient_id
    ).first()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    # Prepare model input
    input_data = prediction_data.model_dump(
        exclude={"patient_id"}
    )

    input_df = pd.DataFrame([input_data])

    # Generate prediction
    result = int(model.predict(input_df)[0])

    # Calculate prediction confidence
    probabilities = model.predict_proba(input_df)[0]
    confidence = float(max(probabilities)) * 100

    # Convert prediction into label
    prediction_label = (
        "CKD" if result == 0 else "Not CKD"
    )

    # Save prediction in database
    new_record = PredictionRecord(
        patient_id=prediction_data.patient_id,
        **input_data,
        prediction=prediction_label,
        confidence=confidence
    )

    db.add(new_record)
    db.commit()
    db.refresh(new_record)

    return new_record

# Get patient prediction history
@app.get(
    "/patients/{patient_id}/predictions/",
    response_model=list[PredictionHistoryResponse]
)
def get_patient_predictions(
    patient_id: int,
    db: Session = Depends(get_db)
):
    patient = db.query(Patient).filter(
        Patient.patient_id == patient_id
    ).first()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    records = db.query(PredictionRecord).filter(
        PredictionRecord.patient_id == patient_id
    ).order_by(
        PredictionRecord.visit_datetime.desc()
    ).all()

    return records