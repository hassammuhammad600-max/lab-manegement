import os
from datetime import date, datetime, timedelta
from typing import Optional
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Date, DateTime, ForeignKey, Float, Text, func
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./primecare.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

class Patient(Base):
    __tablename__ = "patients"
    id = Column(Integer, primary_key=True)
    mr = Column(String(24), unique=True, index=True, nullable=False)
    name = Column(String(160), nullable=False)
    guardian = Column(String(160), default="")
    phone = Column(String(40), default="")
    age = Column(String(20), default="")
    gender = Column(String(30), default="")
    address = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    visits = relationship("Visit", back_populates="patient")

class Visit(Base):
    __tablename__ = "visits"
    id = Column(Integer, primary_key=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    visit_date = Column(Date, default=date.today)
    visit_type = Column(String(60), default="OPD")
    notes = Column(Text, default="")
    patient = relationship("Patient", back_populates="visits")

class Maternity(Base):
    __tablename__ = "maternity"
    id = Column(Integer, primary_key=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True)
    mr = Column(String(24), nullable=True)
    patient_name = Column(String(160), default="")
    booking_date = Column(Date, default=date.today)
    pregnancy_month = Column(Integer, default=4)
    due_date = Column(Date, nullable=True)
    status = Column(String(30), default="Booked")
    arrival_note = Column(Text, default="")

class ServiceRecord(Base):
    __tablename__ = "service_records"
    id = Column(Integer, primary_key=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True)
    mr = Column(String(24), nullable=True)
    patient_name = Column(String(160), default="Walk-in")
    service_type = Column(String(60), default="Lab")
    service_date = Column(Date, default=date.today)
    notes = Column(Text, default="")
    charge = Column(Float, default=0)

class Discharge(Base):
    __tablename__ = "discharges"
    id = Column(Integer, primary_key=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    mr = Column(String(24), nullable=False)
    discharged_at = Column(DateTime, default=datetime.now)
    case_type = Column(String(80), default="Normal Delivery")
    remarks = Column(Text, default="")

class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True)
    mr = Column(String(24), nullable=True)
    patient_name = Column(String(160), default="Walk-in")
    description = Column(String(240), default="Service")
    amount = Column(Float, default=0)
    received = Column(Float, default=0)
    invoice_date = Column(Date, default=date.today)

class Expense(Base):
    __tablename__ = "expenses"
    id = Column(Integer, primary_key=True)
    title = Column(String(180), nullable=False)
    category = Column(String(80), default="Other")
    amount = Column(Float, default=0)
    expense_date = Column(Date, default=date.today)

class StockItem(Base):
    __tablename__ = "stock_items"
    id = Column(Integer, primary_key=True)
    name = Column(String(180), nullable=False)
    quantity = Column(Integer, default=0)
    batch = Column(String(80), default="")
    expiry = Column(Date, nullable=True)

class Package(Base):
    __tablename__ = "packages"
    id = Column(Integer, primary_key=True)
    name = Column(String(160), nullable=False)
    package_type = Column(String(40), default="Fixed")
    included_items = Column(Text, default="")

Base.metadata.create_all(bind=engine)
app = FastAPI(title="PrimeCare VIP")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SESSION_SECRET", "CHANGE-THIS-SECRET-BEFORE-DEPLOYMENT"), https_only=False, same_site="lax")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

ADMIN_USER = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASS = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")

def db_session():
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.close()
        raise

def require_login(request: Request):
    if not request.session.get("user"):
        raise HTTPException(status_code=401, detail="Please log in")

def auto_update_maternity(db):
    today = date.today()
    for m in db.query(Maternity).filter(Maternity.status == "Booked").all():
        # Four-month booking advances to the due/unbooked queue after three calendar months.
        if m.pregnancy_month >= 7 or (m.pregnancy_month == 4 and m.booking_date and today >= (m.booking_date + timedelta(days=90))):
            m.status = "Due / Unbooked"
    db.commit()

def next_mr(db):
    latest = db.query(Patient).order_by(Patient.id.desc()).first()
    number = latest.id if latest else 0
    return f"MR-{number + 1:06d}"

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if not request.session.get("user"):
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse("index.html", {"request": request, "user": request.session.get("user")})

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": ""})

@app.post("/login", response_class=HTMLResponse)
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    if username == ADMIN_USER and password == ADMIN_PASS:
        request.session["user"] = username
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "error": "Username or password is incorrect."}, status_code=401)

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)

@app.get("/api/summary")
def summary(request: Request):
    require_login(request); db=db_session()
    try:
        auto_update_maternity(db)
        today=date.today()
        return {"patients":db.query(Patient).count(),"today_visits":db.query(Visit).filter(Visit.visit_date==today).count(),"maternity":db.query(Maternity).count(),"due":db.query(Maternity).filter(Maternity.status=="Due / Unbooked").count(),"invoices":db.query(func.coalesce(func.sum(Invoice.amount),0)).scalar(),"expenses":db.query(func.coalesce(func.sum(Expense.amount),0)).scalar()}
    finally: db.close()

@app.get("/api/patients")
def patients(request: Request, q: str=""):
    require_login(request); db=db_session()
    try:
        query=db.query(Patient)
        if q: query=query.filter((Patient.mr.ilike(f"%{q}%")) | (Patient.name.ilike(f"%{q}%")) | (Patient.phone.ilike(f"%{q}%")))
        return [{"mr":p.mr,"name":p.name,"phone":p.phone,"age":p.age,"gender":p.gender,"address":p.address,"created":p.created_at.strftime("%Y-%m-%d")} for p in query.order_by(Patient.id.desc()).limit(300).all()]
    finally: db.close()

@app.post("/api/patients")
def create_patient(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        if not payload.get("name", "").strip(): raise HTTPException(400,"Patient name is required")
        p=Patient(mr=next_mr(db),name=payload["name"].strip(),guardian=payload.get("guardian",""),phone=payload.get("phone",""),age=payload.get("age",""),gender=payload.get("gender",""),address=payload.get("address",""))
        db.add(p); db.commit(); db.refresh(p)
        return {"mr":p.mr,"name":p.name}
    finally: db.close()

@app.get("/api/patients/{mr}")
def patient_profile(request: Request, mr: str):
    require_login(request); db=db_session()
    try:
        p=db.query(Patient).filter_by(mr=mr).first()
        if not p: raise HTTPException(404,"Patient not found")
        visits=db.query(Visit).filter_by(patient_id=p.id).order_by(Visit.visit_date.desc()).all()
        return {"patient":{"mr":p.mr,"name":p.name,"guardian":p.guardian,"phone":p.phone,"age":p.age,"gender":p.gender,"address":p.address},"visits":[{"date":v.visit_date.isoformat(),"type":v.visit_type,"notes":v.notes} for v in visits],"visit_count":len(visits)}
    finally: db.close()

@app.post("/api/visits")
def create_visit(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        p=db.query(Patient).filter_by(mr=payload.get("mr")).first()
        if not p: raise HTTPException(404,"MR number not found. Use independent service / walk-in entry if this is not a registered patient.")
        v=Visit(patient_id=p.id,visit_date=date.fromisoformat(payload.get("date") or date.today().isoformat()),visit_type=payload.get("type","OPD"),notes=payload.get("notes",""))
        db.add(v); db.commit(); return {"ok":True}
    finally: db.close()

@app.get("/api/maternity")
def get_maternity(request: Request):
    require_login(request); db=db_session()
    try:
        auto_update_maternity(db)
        return [{"id":m.id,"mr":m.mr or "—","name":m.patient_name,"booking_date":m.booking_date.isoformat() if m.booking_date else "","month":m.pregnancy_month,"due_date":m.due_date.isoformat() if m.due_date else "","status":m.status} for m in db.query(Maternity).order_by(Maternity.id.desc()).all()]
    finally: db.close()

@app.post("/api/maternity")
def create_maternity(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        mr=payload.get("mr","").strip(); p=db.query(Patient).filter_by(mr=mr).first() if mr else None
        name=payload.get("name","").strip() or (p.name if p else "")
        if not name: raise HTTPException(400,"Enter a patient name or valid MR number")
        month=int(payload.get("month",4)); booking=date.fromisoformat(payload.get("booking_date") or date.today().isoformat())
        status="Due / Unbooked" if month>=7 else "Booked"
        m=Maternity(patient_id=p.id if p else None,mr=p.mr if p else None,patient_name=name,booking_date=booking,pregnancy_month=month,due_date=date.fromisoformat(payload["due_date"]) if payload.get("due_date") else None,status=status)
        db.add(m); db.commit(); return {"ok":True,"status":status,"mr":p.mr if p else None}
    finally: db.close()

@app.post("/api/maternity/{mid}/arrival")
def maternity_arrival(request: Request, mid: int, payload: dict):
    require_login(request); db=db_session()
    try:
        m=db.query(Maternity).filter_by(id=mid).first()
        if not m: raise HTTPException(404,"Booking not found")
        m.status="Due / Unbooked"; m.arrival_note=payload.get("note","Arrival recorded only; no OPD or treatment")
        db.commit(); return {"ok":True}
    finally: db.close()

@app.post("/api/services")
def independent_service(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        mr=payload.get("mr","").strip(); p=db.query(Patient).filter_by(mr=mr).first() if mr else None
        # Independent service does not require registration; name and service are enough.
        name=(p.name if p else payload.get("name","Walk-in").strip()) or "Walk-in"
        s=ServiceRecord(patient_id=p.id if p else None,mr=p.mr if p else None,patient_name=name,service_type=payload.get("type","Lab"),service_date=date.fromisoformat(payload.get("date") or date.today().isoformat()),notes=payload.get("notes",""),charge=float(payload.get("charge") or 0))
        db.add(s); db.commit(); return {"ok":True}
    finally: db.close()

@app.get("/api/services")
def services(request: Request):
    require_login(request); db=db_session()
    try:
        return [{"mr":s.mr or "Walk-in","name":s.patient_name,"type":s.service_type,"date":s.service_date.isoformat(),"notes":s.notes,"charge":s.charge} for s in db.query(ServiceRecord).order_by(ServiceRecord.id.desc()).limit(300).all()]
    finally: db.close()

@app.post("/api/discharges")
def create_discharge(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        p=db.query(Patient).filter_by(mr=payload.get("mr","")).first()
        if not p: raise HTTPException(404,"Patient MR not found")
        d=Discharge(patient_id=p.id,mr=p.mr,discharged_at=datetime.now(),case_type=payload.get("case_type","Normal Delivery"),remarks=payload.get("remarks",""))
        db.add(d); db.commit(); return {"ok":True,"discharged_at":d.discharged_at.strftime("%d %b %Y, %I:%M %p")}
    finally: db.close()

@app.get("/api/discharges")
def discharges(request: Request):
    require_login(request); db=db_session()
    try:
        return [{"mr":d.mr,"time":d.discharged_at.strftime("%d %b %Y, %I:%M %p"),"case_type":d.case_type,"remarks":d.remarks} for d in db.query(Discharge).order_by(Discharge.id.desc()).limit(300).all()]
    finally: db.close()

@app.post("/api/invoices")
def create_invoice(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        mr=payload.get("mr","").strip(); p=db.query(Patient).filter_by(mr=mr).first() if mr else None
        name=p.name if p else payload.get("name","Walk-in")
        amount=float(payload.get("amount") or 0); received=float(payload.get("received") or 0)
        if amount<=0 or received<0 or received>amount: raise HTTPException(400,"Check invoice and received amount")
        inv=Invoice(mr=p.mr if p else None,patient_name=name,description=payload.get("description","Service"),amount=amount,received=received)
        db.add(inv); db.commit(); return {"ok":True}
    finally: db.close()

@app.get("/api/invoices")
def invoices(request: Request):
    require_login(request); db=db_session()
    try:
        return [{"mr":i.mr or "Walk-in","name":i.patient_name,"description":i.description,"amount":i.amount,"received":i.received,"balance":i.amount-i.received,"date":i.invoice_date.isoformat()} for i in db.query(Invoice).order_by(Invoice.id.desc()).limit(300).all()]
    finally: db.close()

@app.post("/api/expenses")
def create_expense(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        amount=float(payload.get("amount") or 0)
        if not payload.get("title") or amount<=0: raise HTTPException(400,"Enter expense title and amount")
        e=Expense(title=payload["title"],category=payload.get("category","Other"),amount=amount,expense_date=date.fromisoformat(payload.get("date") or date.today().isoformat()))
        db.add(e); db.commit(); return {"ok":True}
    finally: db.close()

@app.get("/api/expenses")
def get_expenses(request: Request):
    require_login(request); db=db_session()
    try:
        return [{"title":e.title,"category":e.category,"amount":e.amount,"date":e.expense_date.isoformat()} for e in db.query(Expense).order_by(Expense.id.desc()).limit(300).all()]
    finally: db.close()

@app.post("/api/stock")
def add_stock(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        if not payload.get("name") or int(payload.get("quantity") or 0)<0: raise HTTPException(400,"Enter valid stock item and quantity")
        s=StockItem(name=payload["name"],quantity=int(payload.get("quantity") or 0),batch=payload.get("batch",""),expiry=date.fromisoformat(payload["expiry"]) if payload.get("expiry") else None)
        db.add(s); db.commit(); return {"ok":True}
    finally: db.close()

@app.get("/api/stock")
def get_stock(request: Request):
    require_login(request); db=db_session()
    try:
        return [{"name":s.name,"quantity":s.quantity,"batch":s.batch,"expiry":s.expiry.isoformat() if s.expiry else ""} for s in db.query(StockItem).order_by(StockItem.id.desc()).all()]
    finally: db.close()

@app.post("/api/packages")
def add_package(request: Request, payload: dict):
    require_login(request); db=db_session()
    try:
        if not payload.get("name"): raise HTTPException(400,"Package name required")
        db.add(Package(name=payload["name"],package_type=payload.get("type","Fixed"),included_items=payload.get("items",""))); db.commit(); return {"ok":True}
    finally: db.close()

@app.get("/api/packages")
def get_packages(request: Request):
    require_login(request); db=db_session()
    try: return [{"name":p.name,"type":p.package_type,"items":p.included_items} for p in db.query(Package).order_by(Package.id.desc()).all()]
    finally: db.close()
