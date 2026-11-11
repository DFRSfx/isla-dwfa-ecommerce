from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers

from .models import Category, Coupon, Customer, Order, OrderItem, Payment, Product, Review
from .services import customer_has_purchased_product


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description"]


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "category",
            "category_name",
            "name",
            "slug",
            "sku",
            "description",
            "price",
            "stock",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "category_name", "created_at", "updated_at"]
        # Gerados pelo servidor quando omitidos · generated server-side when omitted
        extra_kwargs = {"slug": {"required": False}, "sku": {"required": False}}

    def create(self, validated_data):
        if not validated_data.get("slug"):
            base = slugify(validated_data["name"]) or "product"
            slug, n = base, 2
            while Product.objects.filter(slug=slug).exists():
                slug, n = f"{base}-{n}", n + 1
            validated_data["slug"] = slug
        if not validated_data.get("sku"):
            validated_data["sku"] = f"SKU-{uuid4().hex[:10].upper()}"
        return super().create(validated_data)

    def validate_price(self, value):
        if value < Decimal("0.00"):
            raise serializers.ValidationError("Price must be greater than or equal to 0.")
        return value

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError("Stock cannot be negative.")
        return value


class CustomerSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = Customer
        fields = ["id", "user", "username", "email", "phone", "address", "created_at"]
        read_only_fields = ["id", "username", "email", "created_at"]


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = ["id", "order", "product", "product_name", "quantity", "unit_price"]
        read_only_fields = ["unit_price"]

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than zero.")
        return value

    def validate(self, attrs):
        product = attrs.get("product")
        quantity = attrs.get("quantity")
        if product and quantity is not None:
            stock = product.stock
            if quantity > stock:
                raise serializers.ValidationError({"quantity": f"Only {stock} in stock."})
        return attrs

    def create(self, validated_data):
        if "unit_price" not in validated_data and "product" in validated_data:
            validated_data["unit_price"] = validated_data["product"].price
        return super().create(validated_data)


class OrderItemNestedSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = ["id", "product", "product_name", "quantity", "unit_price"]
        read_only_fields = ["unit_price"]

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than zero.")
        return value

    def validate(self, attrs):
        product = attrs.get("product")
        quantity = attrs.get("quantity")
        if product and quantity is not None:
            stock = product.stock
            if quantity > stock:
                raise serializers.ValidationError({"quantity": f"Only {stock} in stock."})
        return attrs


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemNestedSerializer(many=True, required=False)
    customer_username = serializers.CharField(source="customer.user.username", read_only=True)
    coupon = serializers.PrimaryKeyRelatedField(
        queryset=Coupon.objects.all(), required=False, allow_null=True
    )
    coupon_code = serializers.CharField(source="coupon.code", read_only=True)
    discount_percent = serializers.IntegerField(source="coupon.discount_percent", read_only=True)
    total = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True, default=Decimal("0.00")
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "customer_username",
            "coupon",
            "coupon_code",
            "discount_percent",
            "status",
            "shipping_address",
            "total",
            "items",
            "created_at",
            "updated_at",
        ]
        # customer vem do request.user (perform_create); para o cliente, status só muda via
        # /pay/ · customer comes from request.user; for customers, status only changes via /pay/
        read_only_fields = ["customer", "status", "total", "created_at", "updated_at"]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        coupon = attrs.get("coupon")
        request = self.context.get("request")
        if coupon and request and request.user.is_authenticated:
            customer = (
                getattr(request.user, "customer", None)
                or Customer.objects.filter(user=request.user).first()
            )
            if customer:
                can_use, msg = coupon.can_be_used_by(customer)
                if not can_use:
                    raise serializers.ValidationError({"coupon": msg})
        return attrs

    def validate_items(self, items):
        # A BD tem UniqueConstraint(order, product): repetir o produto daria 500
        # The DB has UniqueConstraint(order, product): a repeated product would be a 500
        products = [item["product"].pk for item in items]
        if len(products) != len(set(products)):
            raise serializers.ValidationError(
                "Each product may appear only once; use quantity instead."
            )
        return items

    def update(self, instance, validated_data):
        # Itens (e stock) só se definem na criação · items (and stock) are set on creation only
        if "items" in validated_data:
            raise serializers.ValidationError(
                {"items": "Items cannot be changed after the order is created."}
            )
        return super().update(instance, validated_data)

    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        with transaction.atomic():
            order = Order.objects.create(**validated_data)
            for item_data in items_data:
                # Lock the product row so concurrent orders cannot oversell it
                product = Product.objects.select_for_update().get(pk=item_data["product"].pk)
                quantity = item_data.get("quantity", 1)
                if quantity > product.stock:
                    raise serializers.ValidationError(
                        {"items": f"Only {product.stock} in stock for {product.name}."}
                    )
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    unit_price=product.price,
                )
                product.stock -= quantity
                product.save(update_fields=["stock"])
        return order


class GestorOrderSerializer(OrderSerializer):
    """
    Um papel decide: o gestor pode mudar o status (ex.: shipped, cancelled); o dono e o
    total continuam a ser decididos pelo servidor. · A role decides: gestores may change
    status; owner and total are still server-decided.
    """

    class Meta(OrderSerializer.Meta):
        read_only_fields = ["customer", "total", "created_at", "updated_at"]


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "order",
            "amount",
            "status",
            "provider",
            "transaction_id",
            "metadata",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_amount(self, value):
        if value < Decimal("0.00"):
            raise serializers.ValidationError("Amount cannot be negative.")
        return value


class ReviewSerializer(serializers.ModelSerializer):
    customer_username = serializers.CharField(source="customer.user.username", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = Review
        fields = [
            "id",
            "product",
            "product_name",
            "customer",
            "customer_username",
            "rating",
            "title",
            "comment",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "customer",
            "customer_username",
            "product_name",
            "created_at",
            "updated_at",
        ]

    def validate_rating(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        product = attrs.get("product")

        # Validação na criação de nova avaliação
        if (
            self.instance is None
            and request
            and hasattr(request, "user")
            and request.user.is_authenticated
        ):
            customer = Customer.objects.filter(user=request.user).first()
            if not customer:
                raise serializers.ValidationError(
                    "A customer profile is required to review products."
                )

            # Regra de negócio: só pode avaliar se comprou o produto
            if not customer_has_purchased_product(customer, product):
                raise serializers.ValidationError(
                    {
                        "product": (
                            "You can only review products that you have purchased "
                            "in a completed order."
                        )
                    }
                )

            # Regra de negócio: uma única avaliação por produto e cliente
            if Review.objects.filter(customer=customer, product=product).exists():
                raise serializers.ValidationError(
                    {"product": "You have already reviewed this product."}
                )

        return attrs


class CouponSerializer(serializers.ModelSerializer):
    is_valid = serializers.SerializerMethodField()

    class Meta:
        model = Coupon
        fields = [
            "id",
            "code",
            "discount_percent",
            "valid_from",
            "valid_to",
            "max_uses",
            "times_used",
            "is_active",
            "is_valid",
            "created_at",
        ]
        read_only_fields = ["id", "times_used", "is_valid", "created_at"]

    def get_is_valid(self, obj) -> bool:
        return obj.is_valid()

    def validate_code(self, value):
        normalized = value.strip().upper()
        if not normalized:
            raise serializers.ValidationError("Coupon code cannot be empty.")
        return normalized

    def validate_discount_percent(self, value):
        if not (1 <= value <= 100):
            raise serializers.ValidationError("Discount percentage must be between 1 and 100.")
        return value

    def validate(self, attrs):
        valid_from = attrs.get("valid_from") or (
            self.instance.valid_from if self.instance else timezone.now()
        )
        valid_to = attrs.get("valid_to") or (self.instance.valid_to if self.instance else None)
        if valid_from and valid_to and valid_to <= valid_from:
            raise serializers.ValidationError({"valid_to": "valid_to must be after valid_from."})
        return attrs


class CouponValidateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=50)
