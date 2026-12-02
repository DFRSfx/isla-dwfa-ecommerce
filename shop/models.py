from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    sku = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    # Características livres do artigo (material, cor, corte…): objeto simples chave → valor,
    # mostrado num <dl> no detalhe da SPA. JSONB no PostgreSQL.
    attributes = models.JSONField(default=dict, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    # Imagem de produto: o original enviado pelo gestor e duas derivadas WebP geradas
    # pelo servidor (shop/media.py); nunca escritas diretamente pela API
    # Product image: the gestor's original upload plus two server-generated WebP
    # derivatives (shop/media.py); never written directly through the API
    image = models.ImageField(upload_to="products/%Y/%m/", null=True, blank=True)
    image_webp = models.ImageField(upload_to="products/%Y/%m/webp/", null=True, blank=True)
    image_thumb = models.ImageField(upload_to="products/%Y/%m/thumbs/", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="shop_product_price_gte_0",
            ),
            models.CheckConstraint(
                condition=models.Q(stock__gte=0),
                name="shop_product_stock_gte_0",
            ),
        ]
        indexes = [
            models.Index(
                fields=["category", "is_active"],
                name="shop_prod_cat_active_idx",
            ),
            # Índice GIN (jsonb_ops) sobre attributes: acelera @> (contains) e ? (has_key)
            # no PostgreSQL sem cair em Seq Scan.
            GinIndex(
                fields=["attributes"],
                name="shop_prod_attrs_gin_idx",
            ),
        ]

    def __str__(self):
        return self.name


class Customer(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer",
    )
    phone = models.CharField(max_length=32, blank=True)
    address = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.user.username


class OrderStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PAID = "paid", "Paid"
    SHIPPED = "shipped", "Shipped"
    CANCELLED = "cancelled", "Cancelled"


class Order(models.Model):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    coupon = models.ForeignKey(
        "Coupon",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="orders",
    )
    status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING,
    )
    shipping_address = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Quando cada estado foi atingido (preenchido automaticamente em save()); alimenta o
    # acompanhamento da encomenda · when each status was reached (set automatically in
    # save()); feeds order tracking
    paid_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    # Estado -> campo de data a carimbar · status -> timestamp field to stamp
    STATUS_TIMESTAMP_FIELDS = {
        OrderStatus.PAID: "paid_at",
        OrderStatus.SHIPPED: "shipped_at",
        OrderStatus.CANCELLED: "cancelled_at",
    }

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["customer", "status"],
                name="shop_order_cust_status_idx",
            ),
            models.Index(
                fields=["-created_at"],
                name="shop_order_created_desc_idx",
            ),
            models.Index(
                fields=["status", "-created_at"],
                name="shop_order_status_created_idx",
            ),
        ]

    def __str__(self):
        return f"Order #{self.pk} - {self.customer.user.username} ({self.status})"

    def save(self, *args, **kwargs):
        kwargs["update_fields"] = self._stamp_status_change(kwargs.get("update_fields"))
        super().save(*args, **kwargs)
        self._loaded_status = self.status

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        # Estado tal como veio da BD, para detetar transições sem query extra
        # Status as loaded from the DB, to detect transitions without an extra query
        instance._loaded_status = instance.__dict__.get("status")
        return instance

    def _stamp_status_change(self, update_fields):
        """Sets the timestamp for the status being entered; returns the updated update_fields."""
        if self.status == getattr(self, "_loaded_status", None):
            return update_fields
        field = self.STATUS_TIMESTAMP_FIELDS.get(self.status)
        if field is None or getattr(self, field) is not None:
            return update_fields
        setattr(self, field, timezone.now())
        if self.status == OrderStatus.SHIPPED and self.paid_at is None:
            # Expedida implica paga · shipped implies paid
            self.paid_at = getattr(self, field)
            if update_fields is not None:
                update_fields = {*update_fields, "paid_at"}
        if update_fields is not None:
            update_fields = {*update_fields, field}
        return update_fields


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order", "product"],
                name="shop_orderitem_order_product_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="shop_orderitem_quantity_gt_0",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0),
                name="shop_orderitem_unit_price_gte_0",
            ),
        ]

    def __str__(self):
        return f"{self.quantity}x {self.product.name} (Order #{self.order_id})"


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    REFUNDED = "refunded", "Refunded"


class Payment(models.Model):
    order = models.OneToOneField(
        Order,
        on_delete=models.PROTECT,
        related_name="payment",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
    )
    provider = models.CharField(max_length=50, default="stripe")
    transaction_id = models.CharField(max_length=100, blank=True, null=True, unique=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Preenchido pela tarefa do recibo (shop/tasks.py); é a marca de idempotência
    # Set by the receipt task (shop/tasks.py); it is the idempotency marker
    receipt_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="shop_payment_amount_gte_0",
            ),
        ]

    def __str__(self):
        return f"Payment #{self.pk} for Order #{self.order_id} ({self.amount})"


class Review(models.Model):
    """
    Recurso de Membro: Avaliações de Produtos
    Permite aos clientes que compraram um produto avaliá-lo (1 a 5 estrelas) e comentar.
    """

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField(default=5)
    title = models.CharField(max_length=150, blank=True)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "customer"],
                name="shop_review_product_customer_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1) & models.Q(rating__lte=5),
                name="shop_review_rating_range_1_5",
            ),
        ]
        indexes = [
            models.Index(
                fields=["product", "rating"],
                name="shop_review_prod_rating_idx",
            ),
        ]

    def __str__(self):
        return f"Review {self.rating}* on {self.product.name} by {self.customer.user.username}"


class Coupon(models.Model):
    """
    Recurso de Membro: Cupões de Desconto
    Permite à gestão criar cupões de desconto em percentagem
    com janela de validade e limite de utilizações.
    """

    code = models.CharField(max_length=50, unique=True)
    discount_percent = models.PositiveIntegerField()
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()
    max_uses = models.PositiveIntegerField(default=100)
    times_used = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(discount_percent__gte=1) & models.Q(discount_percent__lte=100),
                name="shop_coupon_discount_range_1_100",
            ),
            models.CheckConstraint(
                condition=models.Q(times_used__lte=models.F("max_uses")),
                name="shop_coupon_times_used_lte_max",
            ),
            models.CheckConstraint(
                condition=models.Q(valid_to__gt=models.F("valid_from")),
                name="shop_coupon_valid_to_gt_from",
            ),
            models.UniqueConstraint(
                fields=["is_featured"],
                condition=models.Q(is_featured=True),
                name="shop_coupon_single_featured",
            ),
        ]
        indexes = [
            models.Index(
                fields=["code", "is_active"],
                name="shop_coupon_code_active_idx",
            ),
        ]

    def __str__(self):
        return f"Coupon {self.code} (-{self.discount_percent}%)"

    def is_valid(self):
        now = timezone.now()
        return (
            self.is_active
            and self.valid_from <= now <= self.valid_to
            and self.times_used < self.max_uses
        )

    def can_be_used_by(self, customer):
        """Verifica se o cupão é válido e utilizável (regra: 1 vez por cliente)."""
        if not self.is_valid():
            return False, "Cupão inativo, expirado ou com limite de utilizações atingido."
        if (
            customer
            and customer.orders.filter(coupon=self).exclude(status=OrderStatus.CANCELLED).exists()
        ):
            return False, "Este cupão já foi utilizado por este cliente."
        return True, ""
