from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional

class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=60)
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = ""
    address: str = ""
    national_id: str = Field(min_length=4, max_length=50)

class LoginIn(BaseModel):
    username: str
    password: str

class CustomerIn(BaseModel):
    full_name: str
    phone: str = ""
    email: EmailStr
    address: str = ""
    national_id: str

class AccountIn(BaseModel):
    customer_id: int
    account_type: str = "Savings"
    initial_deposit: float = Field(default=0, ge=0)

class MoneyIn(BaseModel):
    account_id: int
    amount: float = Field(gt=0)
    description: str = ""

class TransferIn(BaseModel):
    from_account_id: int
    to_account_id: int
    amount: float = Field(gt=0)
    description: str = ""

class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    phone: str
    email: str
    address: str
    national_id: str

class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_number: str
    customer_id: int
    account_type: str
    balance: float
    status: str

class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_id: int
    related_account_id: Optional[int]
    transaction_type: str
    amount: float
    balance_after: float
    description: str
    performed_by: str
    created_at: str
