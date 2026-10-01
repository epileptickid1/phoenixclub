from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


# ---------------------------------------------------------------------------
# Категорії
# ---------------------------------------------------------------------------
class CategoryBase(BaseModel):
    name: str


class CategoryCreate(CategoryBase):
    pass


class CategoryResponse(CategoryBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Платформи
# ---------------------------------------------------------------------------
class PlatformBase(BaseModel):
    name: str


class PlatformCreate(PlatformBase):
    pass


class PlatformResponse(PlatformBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Зображення товарів
# ---------------------------------------------------------------------------
class ProductImageResponse(BaseModel):
    id: int
    image_url: str
    is_main: bool

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Товари
# ---------------------------------------------------------------------------
class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    specifications: Optional[str] = None
    price: Decimal
    discount_price: Optional[Decimal] = None
    stock: int = 1
    is_used: bool = False
    category_id: int
    platform_id: Optional[int] = None


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    specifications: Optional[str] = None
    price: Optional[Decimal] = None
    discount_price: Optional[Decimal] = None
    stock: Optional[int] = None
    is_used: Optional[bool] = None
    category_id: Optional[int] = None
    platform_id: Optional[int] = None


class ProductResponse(ProductBase):
    id: int
    created_at: datetime
    images: List[ProductImageResponse] = []
    main_image_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Клієнти
# ---------------------------------------------------------------------------
class CustomerBase(BaseModel):
    first_name: str
    last_name: str
    phone: str
    email: Optional[str] = None


class CustomerCreate(CustomerBase):
    pass


class CustomerResponse(CustomerBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Позиції замовлення та замовлення
# ---------------------------------------------------------------------------
class OrderItemBase(BaseModel):
    product_id: int
    quantity: int
    price_at_purchase: Decimal


class OrderItemCreate(OrderItemBase):
    pass


class OrderItemResponse(OrderItemBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class OrderBase(BaseModel):
    customer_id: int
    status: str = "pending"
    total_amount: Decimal


class OrderCreate(OrderBase):
    items: List[OrderItemCreate]


class OrderResponse(OrderBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    items: List[OrderItemResponse] = []

    model_config = ConfigDict(from_attributes=True)


class CheckoutItem(BaseModel):
    product_id: int
    quantity: int = 1


class CheckoutRequest(BaseModel):
    first_name: str
    last_name: str
    phone: str
    email: Optional[str] = None
    items: List[CheckoutItem]


class OrderStatusUpdate(BaseModel):
    status: str


class AdminOrderResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    customer_phone: str
    customer_email: Optional[str] = None
    status: str
    total_amount: Decimal
    created_at: datetime
    updated_at: Optional[datetime] = None
    items: List[dict] = []

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Ремонт
# ---------------------------------------------------------------------------
class RepairNoteBase(BaseModel):
    note: str


class RepairNoteCreate(RepairNoteBase):
    pass


class RepairNoteResponse(RepairNoteBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RepairRequestBase(BaseModel):
    customer_id: int
    device_name: str
    issue_description: str
    status: str = "received"
    estimated_cost: Optional[Decimal] = None


class RepairRequestCreate(RepairRequestBase):
    pass


class RepairRequestResponse(RepairRequestBase):
    id: int
    created_at: datetime
    notes: List[RepairNoteResponse] = []

    model_config = ConfigDict(from_attributes=True)