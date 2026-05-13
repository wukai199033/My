from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.entities import FormSubmission, Page
from app.schemas.form_submission import FormSubmissionCreate, FormSubmissionResponse

router = APIRouter(prefix="/form-submissions", tags=["form-submissions"])


@router.post("", response_model=FormSubmissionResponse, status_code=status.HTTP_201_CREATED, summary="提交装修表单")
def create_form_submission(
    payload: FormSubmissionCreate,
    db: Session = Depends(get_db),
) -> FormSubmission:
    page = db.get(Page, payload.page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    submission = FormSubmission(**payload.model_dump())
    db.add(submission)
    db.commit()
    db.refresh(submission)
    return submission
