from decimal import Decimal
from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    CheckConstraint,
    BigInteger,
    Index,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Unicode,
    UnicodeText,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
import uuid
from sqlalchemy import Uuid, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID


class Base(DeclarativeBase):
    pass


class StaffSession(Base):
    __tablename__ = 'staff_sessions'
    token_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class StaffAuditEvent(Base):
    __tablename__ = 'staff_audit_events'
    __table_args__ = (Index('ix_staff_audit_events_resource', 'resource_type', 'id'),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(24))
    resource_type: Mapped[str] = mapped_column(String(24))
    resource_id: Mapped[str] = mapped_column(String(64))
    resource_label: Mapped[str | None] = mapped_column(String(255))
    # Keep historical account IDs independently of the life of the account.
    account_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    changes: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))


class Account(SQLAlchemyBaseUserTableUUID, Base):
    __tablename__ = 'accounts'
    first_name: Mapped[str] = mapped_column(String(100), default='', server_default='')
    last_name: Mapped[str] = mapped_column(String(100), default='', server_default='')
    phone: Mapped[str] = mapped_column(String(20), default='', server_default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccountAdminEvent(Base):
    __tablename__ = 'account_admin_events'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('accounts.id'), index=True)
    actor: Mapped[str] = mapped_column(String(150))
    active: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccountSession(Base):
    __tablename__ = 'account_sessions'
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('accounts.id', ondelete='CASCADE'), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class AccountIdentity(Base):
    __tablename__ = 'account_identities'
    __table_args__ = (UniqueConstraint('provider', 'subject', name='uq_account_identity'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('accounts.id', ondelete='CASCADE'), index=True)
    provider: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str] = mapped_column(String(255))


class StoreMessage(Base):
    __tablename__ = 'store_messages'
    __table_args__ = (CheckConstraint("sender IN ('customer','store')", name='ck_store_messages_sender'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey('accounts.id', ondelete='CASCADE'), index=True)
    sender: Mapped[str] = mapped_column(String(20))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    products: Mapped[List["Product"]] = relationship(back_populates="category")


class Platform(Base):
    __tablename__ = "platforms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    products: Mapped[List["Product"]] = relationship(back_populates="platform")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint('price >= 0 AND (discount_price IS NULL OR (discount_price >= 0 AND discount_price <= price))', name='ck_products_prices'),
        CheckConstraint('stock >= 0', name='ck_products_stock'),
        Index('ix_products_category_created', 'category_id', 'created_at', 'id'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False)
    platform_id: Mapped[Optional[int]] = mapped_column(ForeignKey("platforms.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(UnicodeText, nullable=True)
    specifications: Mapped[Optional[str]] = mapped_column(UnicodeText, nullable=True)
    
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    discount_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    stock: Mapped[int] = mapped_column(Integer, default=1, server_default='0', nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False, server_default='false', nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    category: Mapped["Category"] = relationship(back_populates="products")
    platform: Mapped[Optional["Platform"]] = relationship(back_populates="products")
    images: Mapped[List["ProductImage"]] = relationship(
        back_populates="product", cascade="all, delete-orphan", lazy="selectin"
    )
    order_items: Mapped[List["OrderItem"]] = relationship(back_populates="product")


class ProductImage(Base):
    __tablename__ = "product_images"
    __table_args__ = (Index('ix_product_images_product_id', 'product_id'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    is_main: Mapped[bool] = mapped_column(Boolean, default=False, server_default='false', nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), server_default=func.now())

    product: Mapped["Product"] = relationship(back_populates="images")


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    orders: Mapped[List["Order"]] = relationship(back_populates="customer")
    repair_requests: Mapped[List["RepairRequest"]] = relationship(back_populates="customer")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint('total_amount >= 0', name='ck_orders_total'),
        CheckConstraint("status IN ('pending','paid','shipped','completed','cancelled','новий','підтверджено','відправлено','виконано','скасовано')", name='ck_orders_status'),
        Index('ix_orders_created', 'created_at', 'id'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    account_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey('accounts.id'), index=True)
    delivery_snapshot: Mapped[Optional[dict]] = mapped_column(JSONB)
    delivery_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default='0', default=0)
    payment_method: Mapped[Optional[str]] = mapped_column(String(100))
    payment_status: Mapped[str] = mapped_column(String(30), server_default='unknown', default='unknown')
    status: Mapped[str] = mapped_column(String(50), default="pending", server_default='pending', nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default='0.00', nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    checkout_key: Mapped[Optional[str]] = mapped_column(String(36), unique=True)
    request_hash: Mapped[Optional[str]] = mapped_column(String(64))
    inventory_reserved: Mapped[bool] = mapped_column(Boolean, default=False, server_default='false', nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="orders")
    items: Mapped[List["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint('quantity > 0 AND price_at_purchase >= 0', name='ck_order_items_values'),
        Index('ix_order_items_product_id', 'product_id'),
        Index('ix_order_items_order_id', 'order_id'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    product_name: Mapped[Optional[str]] = mapped_column(String(255))
    price_at_purchase: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship(back_populates="order_items")


class OrderEvent(Base):
    __tablename__ = 'order_events'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id', ondelete='CASCADE'), index=True)
    actor: Mapped[str] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(50))
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RepairRequest(Base):
    __tablename__ = "repair_requests"
    __table_args__ = (
        CheckConstraint('estimated_cost >= 0', name='ck_repairs_cost'),
        CheckConstraint("status IN ('received','diagnosing','awaiting_parts','repairing','ready','returned','under_review','accepted','rejected','in_transit_to_center','under_repair','in_transit_to_customer','delivered','cancelled')", name='ck_repairs_status'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    account_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey('accounts.id'), index=True)
    call_me: Mapped[bool] = mapped_column(Boolean, server_default='false', default=False)
    quote_approved: Mapped[bool] = mapped_column(Boolean, server_default='false', default=False)
    revision: Mapped[int] = mapped_column(Integer, server_default='0', default=0)
    device_name: Mapped[str] = mapped_column(String(255), nullable=False)
    issue_description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="received", server_default='received', nullable=False)
    estimated_cost: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    customer: Mapped["Customer"] = relationship(back_populates="repair_requests")
    notes: Mapped[List["RepairNote"]] = relationship(back_populates="repair_request", cascade="all, delete-orphan")


class RepairNote(Base):
    __tablename__ = "repair_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    repair_id: Mapped[int] = mapped_column(ForeignKey("repair_requests.id", ondelete="CASCADE"), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    repair_request: Mapped["RepairRequest"] = relationship(back_populates="notes")


class RepairEvent(Base):
    __tablename__ = 'repair_events'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    repair_id: Mapped[int] = mapped_column(ForeignKey('repair_requests.id', ondelete='CASCADE'), index=True)
    actor: Mapped[str] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(50))
    note: Mapped[str] = mapped_column(Text)
    quoted_cost: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
