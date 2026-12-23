import secrets, string
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError
from .database import Base, engine, get_db
from .models import User, Customer, Account, Transaction, Employee
from .schemas import RegisterIn, LoginIn, CustomerIn, AccountIn, MoneyIn, TransferIn
from .security import hash_password, verify_password, create_access_token
from .deps import current_user, require_staff, require_admin

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Bank Management System API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def account_no():
    return "BK" + "".join(secrets.choice(string.digits) for _ in range(10))

def customer_dict(c):
    return {"id": c.id, "full_name": c.full_name, "phone": c.phone, "email": c.email, "address": c.address, "national_id": c.national_id}

def account_dict(a):
    return {"id": a.id, "account_number": a.account_number, "customer_id": a.customer_id, "customer_name": a.customer.full_name, "account_type": a.account_type, "balance": round(a.balance, 2), "status": a.status}

def tx_dict(t):
    return {"id": t.id, "account_id": t.account_id, "related_account_id": t.related_account_id, "transaction_type": t.transaction_type, "amount": round(t.amount, 2), "balance_after": round(t.balance_after, 2), "description": t.description, "performed_by": t.performed_by, "created_at": t.created_at.isoformat(sep=" ", timespec="seconds")}

@app.get("/")
def root():
    return {"message": "Bank Management System API is running", "docs": "/docs"}

@app.post("/api/auth/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(or_(User.username == data.username, User.email == data.email))):
        raise HTTPException(400, "اسم المستخدم أو البريد الإلكتروني مستخدم مسبقاً")
    if db.scalar(select(Customer).where(Customer.national_id == data.national_id)):
        raise HTTPException(400, "الرقم الوطني مسجل مسبقاً")
    user = User(username=data.username, email=data.email, password_hash=hash_password(data.password), role="customer")
    db.add(user); db.flush()
    customer = Customer(user_id=user.id, full_name=data.full_name, phone=data.phone, email=data.email, address=data.address, national_id=data.national_id)
    db.add(customer); db.commit()
    return {"message": "تم إنشاء حساب العميل بنجاح"}

@app.post("/api/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == data.username))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "اسم المستخدم أو كلمة المرور غير صحيحة")
    if not user.is_active: raise HTTPException(403, "الحساب غير فعال")
    token = create_access_token(user.id, user.role)
    return {"access_token": token, "token_type": "bearer", "role": user.role, "username": user.username}

@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return {"id": user.id, "username": user.username, "email": user.email, "role": user.role}

@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), user=Depends(require_staff)):
    return {
        "customers": db.scalar(select(func.count(Customer.id))) or 0,
        "accounts": db.scalar(select(func.count(Account.id))) or 0,
        "total_balance": round(db.scalar(select(func.coalesce(func.sum(Account.balance), 0))) or 0, 2),
        "transactions": db.scalar(select(func.count(Transaction.id))) or 0
    }

@app.get("/api/customers")
def list_customers(db: Session = Depends(get_db), user=Depends(require_staff)):
    return [customer_dict(c) for c in db.scalars(select(Customer).order_by(Customer.id.desc())).all()]

@app.post("/api/customers")
def add_customer(data: CustomerIn, db: Session = Depends(get_db), user=Depends(require_staff)):
    if db.scalar(select(Customer).where(or_(Customer.email == data.email, Customer.national_id == data.national_id))):
        raise HTTPException(400, "البريد أو الرقم الوطني مستخدم مسبقاً")
    c = Customer(**data.model_dump()); db.add(c)
    try: db.commit()
    except IntegrityError: db.rollback(); raise HTTPException(400, "تعذر إضافة العميل: تحقق من البيانات")
    db.refresh(c); return customer_dict(c)

@app.put("/api/customers/{customer_id}")
def update_customer(customer_id: int, data: CustomerIn, db: Session = Depends(get_db), user=Depends(require_staff)):
    c = db.get(Customer, customer_id)
    if not c: raise HTTPException(404, "العميل غير موجود")
    for k,v in data.model_dump().items(): setattr(c,k,v)
    try: db.commit()
    except IntegrityError: db.rollback(); raise HTTPException(400, "البريد أو الرقم الوطني مستخدم")
    db.refresh(c); return customer_dict(c)

@app.delete("/api/customers/{customer_id}")
def delete_customer(customer_id: int, db: Session = Depends(get_db), user=Depends(require_admin)):
    c = db.get(Customer, customer_id)
    if not c: raise HTTPException(404, "العميل غير موجود")
    if c.accounts: raise HTTPException(400, "لا يمكن حذف عميل لديه حسابات مصرفية")
    db.delete(c); db.commit(); return {"message":"تم حذف العميل"}

@app.get("/api/accounts")
def list_accounts(db: Session = Depends(get_db), user=Depends(require_staff)):
    return [account_dict(a) for a in db.scalars(select(Account).order_by(Account.id.desc())).all()]

@app.post("/api/accounts")
def create_account(data: AccountIn, db: Session = Depends(get_db), user=Depends(require_staff)):
    c = db.get(Customer, data.customer_id)
    if not c: raise HTTPException(404, "العميل غير موجود")
    a = Account(account_number=account_no(), customer_id=c.id, account_type=data.account_type, balance=data.initial_deposit)
    db.add(a); db.flush()
    if data.initial_deposit > 0:
        db.add(Transaction(account_id=a.id, transaction_type="Deposit", amount=data.initial_deposit, balance_after=data.initial_deposit, description="Initial deposit", performed_by=user.username))
    db.commit(); db.refresh(a); return account_dict(a)

def get_active_account(db, account_id):
    a = db.get(Account, account_id)
    if not a: raise HTTPException(404, "الحساب غير موجود")
    if a.status != "Active": raise HTTPException(400, "الحساب غير فعال")
    return a

@app.post("/api/transactions/deposit")
def deposit(data: MoneyIn, db: Session = Depends(get_db), user=Depends(require_staff)):
    a = get_active_account(db, data.account_id)
    a.balance = round(a.balance + data.amount, 2)
    t = Transaction(account_id=a.id, transaction_type="Deposit", amount=data.amount, balance_after=a.balance, description=data.description, performed_by=user.username)
    db.add(t); db.commit(); db.refresh(t); return tx_dict(t)

@app.post("/api/transactions/withdraw")
def withdraw(data: MoneyIn, db: Session = Depends(get_db), user=Depends(require_staff)):
    a = get_active_account(db, data.account_id)
    if a.balance < data.amount: raise HTTPException(400, "الرصيد غير كافٍ لإتمام عملية السحب")
    a.balance = round(a.balance - data.amount, 2)
    t = Transaction(account_id=a.id, transaction_type="Withdraw", amount=data.amount, balance_after=a.balance, description=data.description, performed_by=user.username)
    db.add(t); db.commit(); db.refresh(t); return tx_dict(t)

@app.post("/api/transactions/transfer")
def transfer(data: TransferIn, db: Session = Depends(get_db), user=Depends(require_staff)):
    if data.from_account_id == data.to_account_id: raise HTTPException(400, "لا يمكن التحويل إلى الحساب نفسه")
    sender = get_active_account(db, data.from_account_id)
    receiver = get_active_account(db, data.to_account_id)
    if sender.balance < data.amount: raise HTTPException(400, "رصيد الحساب المرسل غير كافٍ")
    try:
        sender.balance = round(sender.balance - data.amount, 2)
        receiver.balance = round(receiver.balance + data.amount, 2)
        db.add(Transaction(account_id=sender.id, related_account_id=receiver.id, transaction_type="Transfer Out", amount=data.amount, balance_after=sender.balance, description=data.description or "Transfer sent", performed_by=user.username))
        db.add(Transaction(account_id=receiver.id, related_account_id=sender.id, transaction_type="Transfer In", amount=data.amount, balance_after=receiver.balance, description=data.description or "Transfer received", performed_by=user.username))
        db.commit()
    except Exception:
        db.rollback(); raise HTTPException(500, "فشلت عملية التحويل وتم التراجع عنها")
    return {"message":"تم التحويل بنجاح", "sender_balance":sender.balance, "receiver_balance":receiver.balance}

@app.get("/api/transactions")
def transactions(account_id: int | None = None, db: Session = Depends(get_db), user=Depends(require_staff)):
    q = select(Transaction).order_by(Transaction.id.desc())
    if account_id: q = q.where(or_(Transaction.account_id == account_id, Transaction.related_account_id == account_id))
    return [tx_dict(t) for t in db.scalars(q).all()]

@app.get("/api/accounts/{account_id}/statement")
def statement(account_id: int, db: Session = Depends(get_db), user=Depends(require_staff)):
    a = db.get(Account, account_id)
    if not a: raise HTTPException(404, "الحساب غير موجود")
    txs = db.scalars(select(Transaction).where(or_(Transaction.account_id == account_id, Transaction.related_account_id == account_id)).order_by(Transaction.created_at)).all()
    return {"customer":a.customer.full_name, "account_number":a.account_number, "current_balance":a.balance, "transactions":[tx_dict(t) for t in txs]}

@app.get("/api/my/accounts")
def my_accounts(db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role != "customer" or not user.customer: raise HTTPException(403, "هذه الصفحة مخصصة للعملاء")
    return [account_dict(a) for a in user.customer.accounts]

@app.get("/api/my/transactions")
def my_transactions(db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role != "customer" or not user.customer: raise HTTPException(403, "هذه الصفحة مخصصة للعملاء")
    ids = [a.id for a in user.customer.accounts]
    if not ids: return []
    q = select(Transaction).where(or_(Transaction.account_id.in_(ids), Transaction.related_account_id.in_(ids))).order_by(Transaction.id.desc())
    return [tx_dict(t) for t in db.scalars(q).all()]

@app.get("/api/employees")
def employees(db: Session = Depends(get_db), user=Depends(require_admin)):
    return [{"id":e.id,"full_name":e.full_name,"phone":e.phone,"email":e.email,"position":e.position} for e in db.scalars(select(Employee)).all()]

@app.post("/api/employees")
def add_employee(data: dict, db: Session = Depends(get_db), user=Depends(require_admin)):
    required = ["username","password","full_name","email"]
    if any(not data.get(k) for k in required): raise HTTPException(400, "أدخل username وpassword وfull_name وemail")
    if db.scalar(select(User).where(or_(User.username==data["username"], User.email==data["email"]))): raise HTTPException(400,"اسم المستخدم أو البريد مستخدم")
    u = User(username=data["username"], email=data["email"], password_hash=hash_password(data["password"]), role="employee")
    db.add(u); db.flush()
    e = Employee(user_id=u.id, full_name=data["full_name"], email=data["email"], phone=data.get("phone",""), position=data.get("position","Bank Employee"))
    db.add(e); db.commit()
    return {"message":"تم إنشاء الموظف"}
