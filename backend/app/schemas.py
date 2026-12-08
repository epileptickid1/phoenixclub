from datetime import datetime
from decimal import Decimal
from typing import Annotated, List, Literal, Optional
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Money = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
PositiveId = Annotated[int, Field(gt=0)]
Stock = Annotated[int, Field(ge=0, le=1000000)]
OrderStatus = Literal['новий', 'підтверджено', 'відправлено', 'виконано', 'скасовано']


# ---------------------------------------------------------------------------
# Категорії
# ---------------------------------------------------------------------------
class CategoryBase(BaseModel):
    name: Name


class CategoryCreate(CategoryBase):
    pass


class CategoryResponse(CategoryBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Платформи
# ---------------------------------------------------------------------------
class PlatformBase(BaseModel):
    name: Name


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
    name: ProductName
    price: Money
    discount_price: Optional[Money] = None
    stock: Stock = 1
    category_id: PositiveId
    platform_id: Optional[PositiveId] = None
    description: Optional[str] = Field(default=None, max_length=50000)
    specifications: Optional[str] = Field(default=None, max_length=50000)

    @model_validator(mode='after')
    def validate_discount(self):
        if self.discount_price is not None and self.discount_price > self.price:
            raise ValueError('Discount price must not exceed the regular price')
        return self


class ProductUpdate(BaseModel):
    name: Optional[ProductName] = None
    description: Optional[str] = Field(default=None, max_length=50000)
    specifications: Optional[str] = Field(default=None, max_length=50000)
    price: Optional[Money] = None
    discount_price: Optional[Money] = None
    stock: Optional[Stock] = None
    is_used: Optional[bool] = None
    category_id: Optional[PositiveId] = None
    platform_id: Optional[PositiveId] = None

    @model_validator(mode='after')
    def reject_required_nulls(self):
        for name in ('name', 'price', 'stock', 'is_used', 'category_id'):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f'{name} cannot be null')
        return self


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
    product_id: PositiveId
    quantity: int = Field(default=1, ge=1, le=100)


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    first_name: Name
    last_name: Name
    phone: str = Field(min_length=7, max_length=30)
    email: Optional[str] = Field(default=None, max_length=255)
    items: List[CheckoutItem] = Field(min_length=1, max_length=100)
    delivery_method: str = Field(max_length=100)
    delivery_city: Name
    delivery_destination: str = Field(min_length=1, max_length=500)
    payment_method: str = Field(max_length=100)
    options_revision: str = Field(min_length=64, max_length=64)
    expected_total: Optional[Decimal] = Field(default=None, ge=0, le=99999999.99, decimal_places=2)

    @field_validator('phone')
    @classmethod
    def normalize_phone(cls, value):
        import re
        value = re.sub(r'[\s().-]', '', value)
        if not re.fullmatch(r'\+?[0-9]{7,15}', value):
            raise ValueError('Enter a valid phone number with 7 to 15 digits')
        return value

    @field_validator('email')
    @classmethod
    def validate_email(cls, value):
        import re
        if not value or not value.strip():
            return None
        value = value.strip()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            raise ValueError('Enter a valid email address')
        return value


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class AdminOrderSearch(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    page: int = Field(default=1, ge=1, le=1000000)
    page_size: int = Field(default=20, ge=1, le=100)
    status: OrderStatus | None = None
    order_id: int | None = Field(default=None, ge=1, le=2**31 - 1)
    created_from: AwareDatetime | None = None
    created_before: AwareDatetime | None = None
    phone: str = Field(default='', max_length=40)
    email: str = Field(default='', max_length=320)


class AdminOrderResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    customer_phone: str
    customer_email: Optional[str] = None
    status: str
    payment_status: str = 'unknown'
    delivery_amount: Decimal = Decimal('0')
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
