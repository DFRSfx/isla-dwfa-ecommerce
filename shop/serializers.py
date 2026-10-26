from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from .models import Category, Customer, Order, OrderItem, Payment, Product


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
    total = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True, default=Decimal("0.00")
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "customer_username",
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
