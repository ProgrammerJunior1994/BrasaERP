from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class AuthRegister(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=256)
    display_name: str = Field(min_length=1, max_length=160)


class AuthLogin(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    display_name: str = Field(min_length=1, max_length=160)


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    email: EmailStr


class PasswordResetConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class OrderItem(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    productId: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=160)
    quantity: int = Field(gt=0, le=999)
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    note: str = Field(default="", max_length=250)


class OrderCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    table: str = Field(min_length=1, max_length=80)
    items: list[OrderItem] = Field(min_length=1, max_length=100)


class PaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_method: Literal["Efectivo", "Tarjeta", "Transferencia"]


class ProductBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80)
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    min_stock: int = Field(default=10, ge=0)
    image_index: int = Field(default=0, ge=0, le=3)


class ProductCreate(ProductBase):
    stock: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    min_stock: int | None = Field(default=None, ge=0)
    image_index: int | None = Field(default=None, ge=0, le=3)

    @model_validator(mode="after")
    def validate_changes(self) -> "ProductUpdate":
        if not self.model_fields_set:
            raise ValueError("Indica al menos un campo para actualizar.")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Los campos del producto no pueden ser nulos.")
        return self


class StockAdjustment(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    quantity_delta: int
    note: str = Field(min_length=1, max_length=250)

    @model_validator(mode="after")
    def validate_delta(self) -> "StockAdjustment":
        if self.quantity_delta == 0:
            raise ValueError("El ajuste debe ser distinto de cero.")
        return self


class ProductOut(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StockMovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    quantity_delta: int
    note: str
    created_at: datetime


class ClientBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    full_name: str = Field(min_length=1, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=5, max_length=32)
    notes: str | None = Field(default=None, max_length=4000)


class ClientCreate(ClientBase):
    pass


class ClientUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=5, max_length=32)
    notes: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def validate_changes(self) -> "ClientUpdate":
        if not self.model_fields_set:
            raise ValueError("Indica al menos un campo para actualizar.")
        if "full_name" in self.model_fields_set and self.full_name is None:
            raise ValueError("El nombre no puede ser nulo.")
        return self


class ClientOut(ClientBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
