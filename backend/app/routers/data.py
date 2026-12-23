"""Import sales files (analyst+), download the template and export reports."""
from __future__ import annotations

import io

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import analyst_or_admin, any_member
from ..models import User
from ..services import analytics as A
from ..services.audit import log
from ..services.ingest import TEMPLATE, SalesImportError, import_sales, read_file
from ..services.reports import excel_report
from .analytics import Scope, scope

router = APIRouter(prefix="/api/data", tags=["data"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/template")
def template(_: User = Depends(any_member)):
    buf = io.StringIO()
    TEMPLATE.to_csv(buf, index=False)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="sales_template.csv"'})


@router.post("/upload")
async def upload(file: UploadFile = File(...), user: User = Depends(analyst_or_admin),
                 db: Session = Depends(get_db)):
    name = file.filename or "upload.csv"
    if not name.lower().endswith((".csv", ".xlsx", ".xls")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Upload a .csv or .xlsx file")
    raw = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File is larger than {settings.max_upload_mb} MB")
    try:
        df = read_file(raw, name)
    except SalesImportError as exc:
        raise HTTPException(422, str(exc)) from exc
    report = import_sales(db, user.organization_id, df)
    log(db, user, "data_import", f"{name}: {report.orders_added} orders, {report.lines_added} lines, "
                                 f"{len(report.errors)} rejected rows")
    db.commit()
    return {"rows": report.rows, "orders_added": report.orders_added, "lines_added": report.lines_added,
            "orders_skipped_existing": report.orders_skipped_existing, "errors": report.errors[:50],
            "error_count": len(report.errors)}


@router.get("/export")
def export(s: Scope = Depends(scope), db: Session = Depends(get_db)):
    if s.all_lines.empty:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No sales data yet")
    content = excel_report(s.lines, A.kpis(s.all_lines, s.date_from, s.date_to))
    log(db, s.user, "export", f"Excel report {s.date_from} to {s.date_to}")
    db.commit()
    fname = f"business_report_{s.date_from}_{s.date_to}.xlsx"
    return StreamingResponse(io.BytesIO(content), media_type=XLSX,
                             headers={"Content-Disposition": f'attachment; filename="{fname}"'})
