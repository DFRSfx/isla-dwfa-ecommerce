from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.factories import UserFactory
from shop.models import Category, Customer, Order, OrderItem, OrderStatus, Payment, Product


class Command(BaseCommand):
    help = "Seed database with idempotent sample data for shop"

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

        # 3. Customers
        customers = []
        for i in range(1, num_customers + 1):
            username = f"customer_{i}"
            user, _ = UserFactory._meta.model.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@example.com",
                    "first_name": f"Customer{i}",
                    "last_name": f"User{i}",
                },
            )
            customer, _ = Customer.objects.get_or_create(
                user=user,
                defaults={
                    "phone": f"+35191000{i:04d}",
                    "address": f"Rua Exemplo #{i}, Porto",
                },
            )
            customers.append(customer)

        # 4. Orders & OrderItems & Payments
        for i in range(1, num_orders + 1):
            customer = customers[(i - 1) % len(customers)]
            order, _ = Order.objects.get_or_create(
                id=i,
                defaults={
                    "customer": customer,
                    "status": OrderStatus.PENDING if i % 2 == 1 else OrderStatus.PAID,
                    "shipping_address": f"Address for order #{i}",
                },
            )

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
            Payment.objects.get_or_create(
                order=order,
                defaults={
                    "amount": Decimal("49.99"),
                    "status": "completed" if order.status == OrderStatus.PAID else "pending",
                    "provider": "stripe",
                    "transaction_id": f"txn_{i:06d}",
                    "metadata": {"seeded": True, "order_id": order.id},
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded: {Category.objects.count()} categories, "
                f"{Product.objects.count()} products, {Customer.objects.count()} customers, "
                f"{Order.objects.count()} orders."
            )
        )
