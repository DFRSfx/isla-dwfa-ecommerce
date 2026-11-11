from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.utils import timezone

from shop.models import (
    Category,
    Coupon,
    Customer,
    Order,
    OrderItem,
    OrderStatus,
    Payment,
    PaymentStatus,
    Product,
    Review,
)

User = get_user_model()


class Command(BaseCommand):
    help = (
        "Seed database with idempotent sample data for shop (including gestor and member resources)"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--categories", type=int, default=5, help="Number of categories to seed"
        )
        parser.add_argument("--products", type=int, default=30, help="Number of products to seed")
        parser.add_argument("--customers", type=int, default=15, help="Number of customers to seed")
        parser.add_argument("--orders", type=int, default=25, help="Number of orders to seed")

    @transaction.atomic
    def handle(self, *args, **options):
        num_categories = options["categories"]
        num_products = options["products"]
        num_customers = options["customers"]
        num_orders = options["orders"]

        self.stdout.write(self.style.NOTICE("Seeding shop domain data..."))

        def sync_sequences():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    for table in [
                        "shop_category",
                        "shop_product",
                        "shop_customer",
                        "shop_order",
                        "shop_orderitem",
                        "shop_payment",
                        "shop_review",
                        "shop_coupon",
                    ]:
                        try:
                            cursor.execute(
                                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                                f"COALESCE((SELECT MAX(id) FROM {table}), 1));"
                            )
                        except Exception:
                            pass

        sync_sequences()

        # 0. Gestor (Role: gestores group)
        gestores_group, _ = Group.objects.get_or_create(name="gestores")
        gestor_user, created = User.objects.get_or_create(
            username="gestor",
            defaults={
                "email": "gestor@example.com",
                "first_name": "Gestor",
                "last_name": "Loja",
                "is_staff": True,
            },
        )
        gestor_user.set_password("pass1234")
        gestor_user.save()
        gestor_user.groups.add(gestores_group)

        # 1. Categories
        categories = []
        for i in range(1, num_categories + 1):
            category, _ = Category.objects.get_or_create(
                slug=f"category-{i}",
                defaults={
                    "name": f"Category {i}",
                    "description": f"Description for category {i}",
                },
            )
            categories.append(category)

        # 2. Products
        products = []
        for i in range(1, num_products + 1):
            category = categories[(i - 1) % len(categories)]
            product, _ = Product.objects.get_or_create(
                sku=f"SKU-{i:05d}",
                defaults={
                    "name": f"Product {i}",
                    "slug": f"product-{i}",
                    "category": category,
                    "description": f"High quality product description for item #{i}",
                    "price": Decimal(f"{(i * 10) % 90 + 9}.99"),
                    "stock": 20 + (i * 5) % 100,
                    "is_active": True,
                },
            )
            products.append(product)

        # 3. Customers (at least 3 known owners with pass1234 password)
        customers = []
        for i in range(1, num_customers + 1):
            username = f"cliente{i}" if i <= 3 else f"customer_{i}"
            email = f"{username}@example.com"
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": f"Cliente{i}",
                    "last_name": f"Sobrenome{i}",
                },
            )
            user.set_password("pass1234")
            user.save()

            customer, _ = Customer.objects.get_or_create(
                user=user,
                defaults={
                    "phone": f"+35191000{i:04d}",
                    "address": f"Rua Exemplo #{i}, Porto",
                },
            )
            customers.append(customer)

        # 4. Orders & OrderItems & Payments (covering pending, paid, shipped, cancelled)
        order_statuses = [
            OrderStatus.PENDING,
            OrderStatus.PAID,
            OrderStatus.SHIPPED,
            OrderStatus.CANCELLED,
        ]
        created_orders = []
        for i in range(1, num_orders + 1):
            customer = customers[(i - 1) % len(customers)]
            status = order_statuses[(i - 1) % len(order_statuses)]
            order = (
                Order.objects.filter(shipping_address=f"Address for order #{i}").first()
                or Order.objects.filter(id=i).first()
            )
            if not order:
                order = Order.objects.create(
                    customer=customer,
                    status=status,
                    shipping_address=f"Address for order #{i}",
                )
            else:
                order.customer = customer
                order.status = status
                order.shipping_address = f"Address for order #{i}"
                order.save(update_fields=["customer", "status", "shipping_address"])
            created_orders.append(order)

            # Order items: deterministic selection of 2 products
            prod_sample = [
                products[(i - 1) % len(products)],
                products[(i + 3) % len(products)],
            ]
            for prod in set(prod_sample):
                OrderItem.objects.get_or_create(
                    order=order,
                    product=prod,
                    defaults={
                        "quantity": 2,
                        "unit_price": prod.price,
                    },
                )

            # Payment for order
            payment_status = (
                PaymentStatus.COMPLETED
                if order.status in (OrderStatus.PAID, OrderStatus.SHIPPED)
                else PaymentStatus.PENDING
            )
            Payment.objects.get_or_create(
                order=order,
                defaults={
                    "amount": Decimal("49.99"),
                    "status": payment_status,
                    "provider": "stripe",
                    "transaction_id": f"txn_{i:06d}",
                    "metadata": {"seeded": True, "order_id": order.id},
                },
            )

        # 5. Member 1 Resource: Reviews (seeded for customers with paid/shipped orders)
        now = timezone.now()
        review_count = 0
        for order in created_orders:
            if order.status in (OrderStatus.PAID, OrderStatus.SHIPPED):
                for item in order.items.all():
                    _, created_rev = Review.objects.get_or_create(
                        customer=order.customer,
                        product=item.product,
                        defaults={
                            "rating": 4 if item.product.id % 2 == 0 else 5,
                            "title": f"Excelente produto {item.product.name}!",
                            "comment": (
                                "Comprei este artigo e a qualidade superou as minhas expectativas. "
                                "Recomendo vivamente a compra!"
                            ),
                        },
                    )
                    if created_rev:
                        review_count += 1

        # 6. Member 2 Resource: Coupons
        coupons_data = [
            {
                "code": "BEMVINDO10",
                "discount_percent": 10,
                "valid_from": now - timedelta(days=10),
                "valid_to": now + timedelta(days=60),
                "max_uses": 100,
                "times_used": 5,
                "is_active": True,
            },
            {
                "code": "PROMO20",
                "discount_percent": 20,
                "valid_from": now - timedelta(days=5),
                "valid_to": now + timedelta(days=30),
                "max_uses": 50,
                "times_used": 12,
                "is_active": True,
            },
            {
                "code": "BLACKFRIDAY",
                "discount_percent": 30,
                "valid_from": now - timedelta(days=2),
                "valid_to": now + timedelta(days=90),
                "max_uses": 500,
                "times_used": 42,
                "is_active": True,
            },
            {
                "code": "EXPIRADO",
                "discount_percent": 15,
                "valid_from": now - timedelta(days=30),
                "valid_to": now - timedelta(days=1),
                "max_uses": 20,
                "times_used": 3,
                "is_active": True,
            },
            {
                "code": "ESGOTADO",
                "discount_percent": 50,
                "valid_from": now - timedelta(days=10),
                "valid_to": now + timedelta(days=30),
                "max_uses": 10,
                "times_used": 10,
                "is_active": True,
            },
        ]

        for c_data in coupons_data:
            Coupon.objects.get_or_create(
                code=c_data["code"],
                defaults=c_data,
            )

        # Synchronize PostgreSQL auto-increment sequences at the end
        sync_sequences()

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded: {Category.objects.count()} categories, "
                f"{Product.objects.count()} products, {Customer.objects.count()} customers, "
                f"{Order.objects.count()} orders, {Review.objects.count()} reviews, "
                f"{Coupon.objects.count()} coupons, 1 gestor (gestor@example.com / pass1234)."
            )
        )
