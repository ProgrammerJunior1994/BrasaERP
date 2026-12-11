import os
import hashlib
import smtplib
import secrets
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.message import EmailMessage
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import create_access_token, get_current_user, hash_password, verify_password
from .database import get_db
from .models import (
    Branch,
    Client,
    Order,
    PasswordResetToken,
    Payment,
    Product,
    Restaurant,
    StockMovement,
    User,
    UserRole,
)
from .schemas import (
    AuthLogin,
    AuthRegister,
    ClientCreate,
    ClientOut,
    ClientUpdate,
    OrderCreate,
    PasswordChange,
    PasswordResetConfirm,
    PasswordResetRequest,
    PaymentCreate,
    ProfileUpdate,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    StockAdjustment,
    StockMovementOut,
)


app = FastAPI(
    title="Brasa ERP API",
    description="API PostgreSQL para los módulos Inventario y Clientes.",
    version="1.0.0",
)

frontend_origins: Sequence[str] = tuple(
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    ).split(",")
    if origin.strip()
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(frontend_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


def find_product(
    db: Session,
    product_id: int,
    owner_id: UUID,
    *,
    lock: bool = False,
) -> Product:
    statement = select(Product).where(
        Product.id == product_id,
        Product.owner_id == owner_id,
        Product.is_active.is_(True),
    )
    if lock:
        statement = statement.with_for_update()
    product = db.scalar(statement)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado.")
    return product


def find_client(db: Session, client_id: int, owner_id: UUID) -> Client:
    client = db.scalar(
        select(Client).where(Client.id == client_id, Client.owner_id == owner_id)
    )
    if client is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado.")
    return client


def find_user_branch(db: Session, owner_id: UUID) -> UUID:
    branch_id = db.scalar(
        select(UserRole.branch_id)
        .where(UserRole.user_id == owner_id)
        .order_by(UserRole.id)
        .limit(1)
    )
    if branch_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay una sucursal asociada a esta cuenta.",
        )
    return branch_id


def order_response(order: Order) -> dict[str, object]:
    return {
        "id": order.id,
        "items": order.items,
        "table": order.table_label,
        "waiter": order.waiter,
        "status": order.status,
        "created_at": order.created_at,
        "paid": order.paid,
    }


def send_password_reset_email(email: str, token: str) -> None:
    host = os.getenv("SMTP_HOST")
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    sender = os.getenv("SMTP_FROM")
    if not host or not sender:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El backend no tiene configurado el envío de correo para recuperación.",
        )

    reset_url = (
        f"{os.getenv('FRONTEND_BASE_URL', 'http://localhost:5173').rstrip('/')}"
        f"/reset-password?token={token}"
    )
    message = EmailMessage()
    message["Subject"] = "Restablece tu contraseña de Brasa ERP"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        "Solicitaste restablecer tu contraseña de Brasa ERP. "
        f"Abre este enlace dentro de 30 minutos: {reset_url}"
    )
    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=10) as smtp:
            smtp.starttls()
            if username and password:
                smtp.login(username, password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo enviar el correo de recuperación.",
        ) from error


@app.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: AuthRegister, db: Session = Depends(get_db)) -> dict[str, object]:
    email = str(payload.email).casefold()
    user = User(
        id=uuid4(),
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
    )
    restaurant = Restaurant(id=uuid4(), owner_id=user.id, name=payload.display_name)
    branch = Branch(id=uuid4(), restaurant_id=restaurant.id, name="Sucursal Centro")
    db.add_all(
        [
            user,
            restaurant,
            branch,
            UserRole(user_id=user.id, branch_id=branch.id, role="owner"),
        ]
    )
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una cuenta con ese correo electrónico.",
        ) from error
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": {"id": str(user.id), "email": user.email, "display_name": user.display_name},
    }


@app.post("/auth/login")
def login(payload: AuthLogin, db: Session = Depends(get_db)) -> dict[str, object]:
    user = db.scalar(select(User).where(User.email == str(payload.email).casefold()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": {"id": str(user.id), "email": user.email, "display_name": user.display_name},
    }


@app.get("/auth/me")
def current_user(
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> dict[str, str]:
    user = db.get(User, owner_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="La cuenta ya no existe.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"id": str(user.id), "email": user.email, "display_name": user.display_name}


@app.patch("/auth/profile")
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> dict[str, str]:
    user = db.get(User, owner_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cuenta no encontrada.")
    user.display_name = payload.display_name
    db.commit()
    return {"id": str(user.id), "email": user.email, "display_name": user.display_name}


@app.patch("/auth/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: PasswordChange,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> Response:
    user = db.get(User, owner_id)
    if user is None or not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual es incorrecta.",
        )
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/auth/password-reset/request")
def request_password_reset(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user = db.scalar(select(User).where(User.email == str(payload.email).casefold()))
    if user is not None:
        raw_token = secrets.token_urlsafe(32)
        token = PasswordResetToken(
            user_id=user.id,
            token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(timezone.utc))
        )
        send_password_reset_email(user.email, raw_token)
        db.add(token)
        db.commit()
    return {"message": "Si el correo está registrado, recibirás instrucciones para recuperar la cuenta."}


@app.post("/auth/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    db: Session = Depends(get_db),
) -> Response:
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    reset_token = db.scalar(
        select(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
        )
        .with_for_update()
    )
    now = datetime.now(timezone.utc)
    expires_at = reset_token.expires_at if reset_token is not None else now
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if reset_token is None or expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace no es válido o expiró. Solicita uno nuevo.",
        )
    user = db.get(User, reset_token.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La cuenta no existe.")
    user.password_hash = hash_password(payload.new_password)
    reset_token.used_at = now
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/orders")
def list_orders(
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> list[dict[str, object]]:
    branch_id = find_user_branch(db, owner_id)
    orders = db.scalars(
        select(Order)
        .where(Order.branch_id == branch_id)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(100)
    ).all()
    return [order_response(order) for order in orders]


@app.post("/api/orders", status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> dict[str, object]:
    branch_id = find_user_branch(db, owner_id)
    user = db.get(User, owner_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Cuenta no encontrada.")
    order = Order(
        branch_id=branch_id,
        created_by=owner_id,
        table_label=payload.table,
        waiter=user.display_name,
        items=[item.model_dump(mode="json") for item in payload.items],
        status="Pendiente",
        paid=False,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order_response(order)


def find_order_for_user(db: Session, order_id: int, owner_id: UUID) -> Order:
    branch_id = find_user_branch(db, owner_id)
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.branch_id == branch_id)
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comanda no encontrada.")
    return order


@app.post("/api/orders/{order_id}/advance")
def advance_order(
    order_id: int,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> dict[str, object]:
    order = find_order_for_user(db, order_id, owner_id)
    transitions = {"Pendiente": "Preparando", "Preparando": "Lista", "Lista": "Entregada"}
    next_status = transitions.get(order.status)
    if next_status is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La comanda no puede avanzar desde su estado actual.",
        )
    order.status = next_status
    db.commit()
    db.refresh(order)
    return order_response(order)


@app.post("/api/orders/{order_id}/payment")
def pay_order(
    order_id: int,
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> dict[str, object]:
    order = find_order_for_user(db, order_id, owner_id)
    if order.paid or order.status == "Cancelada":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La comanda ya está pagada o cancelada.",
        )
    amount = sum(
        (
            Decimal(str(item["price"])) * int(item["quantity"])
            for item in order.items
        ),
        Decimal("0"),
    )
    db.add(
        Payment(
            order_id=order.id,
            branch_id=order.branch_id,
            amount=amount,
            payment_method=payload.payment_method,
            collected_by=owner_id,
        )
    )
    order.paid = True
    db.commit()
    db.refresh(order)
    return order_response(order)


@app.post("/api/orders/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> dict[str, object]:
    order = find_order_for_user(db, order_id, owner_id)
    if order.paid:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede cancelar una comanda pagada.",
        )
    order.status = "Cancelada"
    db.commit()
    db.refresh(order)
    return order_response(order)


@app.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/api/products", response_model=list[ProductOut])
def list_products(
    q: str | None = Query(default=None, max_length=120),
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> list[Product]:
    statement = select(Product).where(Product.owner_id == owner_id)
    if not include_inactive:
        statement = statement.where(Product.is_active.is_(True))
    if q is not None and q.strip():
        search = f"%{q.strip()}%"
        statement = statement.where(
            Product.name.ilike(search) | Product.category.ilike(search)
        )
    return list(db.scalars(statement.order_by(func.lower(Product.name))).all())


@app.post(
    "/api/products",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> Product:
    values = payload.model_dump()
    product = Product(owner_id=owner_id, **values)
    db.add(product)
    db.flush()
    if product.stock > 0:
        db.add(
            StockMovement(
                owner_id=owner_id,
                product_id=product.id,
                quantity_delta=product.stock,
                note="Existencia inicial",
            )
        )
    db.commit()
    db.refresh(product)
    return product


@app.patch("/api/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> Product:
    product = find_product(db, product_id, owner_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


@app.delete("/api/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_product(
    product_id: int,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> Response:
    product = find_product(db, product_id, owner_id)
    product.is_active = False
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/api/products/{product_id}/stock-movements", response_model=ProductOut)
def adjust_product_stock(
    product_id: int,
    payload: StockAdjustment,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> Product:
    product = find_product(db, product_id, owner_id, lock=True)
    updated_stock = product.stock + payload.quantity_delta
    if updated_stock < 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El ajuste no puede dejar la existencia por debajo de cero.",
        )

    product.stock = updated_stock
    db.add(
        StockMovement(
            owner_id=owner_id,
            product_id=product.id,
            quantity_delta=payload.quantity_delta,
            note=payload.note,
        )
    )
    db.commit()
    db.refresh(product)
    return product


@app.get(
    "/api/products/{product_id}/stock-movements",
    response_model=list[StockMovementOut],
)
def list_product_stock_movements(
    product_id: int,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> list[StockMovement]:
    find_product(db, product_id, owner_id)
    statement = (
        select(StockMovement)
        .where(
            StockMovement.product_id == product_id,
            StockMovement.owner_id == owner_id,
        )
        .order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
    )
    return list(db.scalars(statement).all())


@app.get("/api/clients", response_model=list[ClientOut])
def list_clients(
    q: str | None = Query(default=None, max_length=160),
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> list[Client]:
    statement = select(Client).where(Client.owner_id == owner_id)
    if q is not None and q.strip():
        search = f"%{q.strip()}%"
        statement = statement.where(
            Client.full_name.ilike(search)
            | Client.email.ilike(search)
            | Client.phone.ilike(search)
        )
    return list(db.scalars(statement.order_by(func.lower(Client.full_name))).all())


@app.post("/api/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_client(
    payload: ClientCreate,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> Client:
    client = Client(owner_id=owner_id, **payload.model_dump())
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


@app.patch("/api/clients/{client_id}", response_model=ClientOut)
def update_client(
    client_id: int,
    payload: ClientUpdate,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> Client:
    client = find_client(db, client_id, owner_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "email" and value is not None:
            value = str(value)
        setattr(client, field, value)
    db.commit()
    db.refresh(client)
    return client


@app.delete("/api/clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(
    client_id: int,
    db: Session = Depends(get_db),
    owner_id: UUID = Depends(get_current_user),
) -> Response:
    client = find_client(db, client_id, owner_id)
    db.delete(client)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
