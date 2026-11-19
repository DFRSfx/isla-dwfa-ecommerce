from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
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

MATERIALS = ["Algodão orgânico", "Linho", "Lã merino", "Ganga"]
COLOURS = ["Cru", "Preto", "Azul-marinho", "Verde-oliva", "Cinza"]
FITS = ["Regular", "Oversized", "Slim"]


def _seed_payment(order, status, provider, transaction_id, metadata):
    """
    One payment per order, for the order's real total, keyed by a stable transaction id.

    Re-running the seed updates it in place; a payment left on this order by an older
    seed under another transaction id is replaced (OneToOne on order, unique txn id).
    """
    amount = sum((i.quantity * i.unit_price for i in order.items.all()), Decimal("0.00"))
    Payment.objects.filter(order=order).exclude(transaction_id=transaction_id).delete()
    defaults = {
        "order": order,
        "amount": amount,
        "status": status,
        "provider": provider,
        "metadata": metadata,
    }
    if status == PaymentStatus.PENDING:
        # Uma encomenda reposta a pendente volta a receber recibo quando for paga (Ficha 05)
        # An order reset to pending gets a receipt again once it is paid (Ficha 05)
        defaults["receipt_sent_at"] = None
    Payment.objects.update_or_create(transaction_id=transaction_id, defaults=defaults)


class Command(BaseCommand):
    help = (
        "Seed database with idempotent sample data for shop (including gestor and member resources)"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--categories", type=int, default=5, help="Number of categories to seed"
        )
        parser.add_argument("--products", type=int, default=40, help="Number of products to seed")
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
                        # Sem try/except: dentro do @transaction.atomic, um erro engolido aqui
                        # abortava a transação e a query seguinte falhava com uma mensagem
                        # enganadora ("current transaction is aborted").
                        cursor.execute(
                            f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM {table}), 1));"
                        )

        sync_sequences()

        # 0. Gestor (Role: gestores group with full shop admin permissions, non-superuser)
        gestores_group, _ = Group.objects.get_or_create(name="gestores")
        shop_permissions = Permission.objects.filter(content_type__app_label="shop")
        gestores_group.permissions.set(shop_permissions)
        gestor_user, created = User.objects.get_or_create(
            username="gestor",
            defaults={
                "email": "gestor@example.com",
                "first_name": "Gestor",
                "last_name": "Loja",
                "is_staff": True,
            },
        )
        gestor_user.is_staff = True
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

        # 2. Products (40 products: SKU-00000..SKU-00039; SKU-0000 matches 10 products)
        products = []
        for i in range(num_products):
            category = categories[i % len(categories)]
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
            # Características para o <dl> do detalhe (também em produtos de seeds anteriores)
            attributes = {
                "Material": MATERIALS[i % len(MATERIALS)],
                "Cor": COLOURS[i % len(COLOURS)],
                "Corte": FITS[i % len(FITS)],
            }
            if product.attributes != attributes:
                product.attributes = attributes
                product.save(update_fields=["attributes"])
            products.append(product)

        # 3. Known Customer 'ana' (required by Ficha 04 handout for login 'ana' / 'pass1234')
        ana_user, _ = User.objects.get_or_create(
            username="ana",
            defaults={
                "email": "ana@example.com",
                "first_name": "Ana",
                "last_name": "Silva",
            },
        )
        ana_user.set_password("pass1234")
        ana_user.save()

        ana_customer, _ = Customer.objects.get_or_create(
            user=ana_user,
            defaults={
                "phone": "+351912345678",
                "address": "Avenida dos Aliados 100, Porto",
            },
        )

        # 4. Other Customers (known owners with pass1234: cliente1, cliente2, cliente3)
        customers = [ana_customer]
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

        # 5. Orders & OrderItems & Payments
        # Ficha 04 requires 'ana' to have 10 orders across statuses (PENDING, PAID, SHIPPED)
        created_orders = []
        ana_statuses = [
            OrderStatus.PENDING,
            OrderStatus.PAID,
            OrderStatus.SHIPPED,
            OrderStatus.PAID,
            OrderStatus.SHIPPED,
            OrderStatus.PENDING,
            OrderStatus.PAID,
            OrderStatus.SHIPPED,
            OrderStatus.PAID,
            OrderStatus.PENDING,
        ]
        for idx, status in enumerate(ana_statuses, start=1):
            shipping_addr = f"Morada de entrega da Ana #{idx}"
            order = Order.objects.filter(
                customer=ana_customer, shipping_address=shipping_addr
            ).first()
            if not order:
                order = Order.objects.create(
                    customer=ana_customer,
                    status=status,
                    shipping_address=shipping_addr,
                )
            else:
                order.status = status
                order.save(update_fields=["status"])
            created_orders.append(order)

            # Order items: 2 distinct products
            prod1 = products[(idx * 2) % len(products)]
            prod2 = products[(idx * 2 + 1) % len(products)]
            for prod in {prod1, prod2}:
                OrderItem.objects.get_or_create(
                    order=order,
                    product=prod,
                    defaults={
                        "quantity": 1 + (idx % 3),
                        "unit_price": prod.price,
                    },
                )

            # Payment
            pay_status = (
                PaymentStatus.COMPLETED
                if order.status in (OrderStatus.PAID, OrderStatus.SHIPPED)
                else PaymentStatus.PENDING
            )
            _seed_payment(
                order,
                pay_status,
                "multibanco",
                f"txn_ana_{idx:05d}",
                {"seeded": True, "user": "ana"},
            )

        # Known customer 'bruno' (Ficha 05: the second user whose task state and
        # notifications ana must never see); one pending and one paid order of his own
        bruno_user, _ = User.objects.get_or_create(
            username="bruno",
            defaults={
                "email": "bruno@example.com",
                "first_name": "Bruno",
                "last_name": "Costa",
            },
        )
        bruno_user.set_password("pass1234")
        bruno_user.save()
        bruno_customer, _ = Customer.objects.get_or_create(
            user=bruno_user,
            defaults={"phone": "+351913456789", "address": "Rua de Santa Catarina 200, Porto"},
        )
        for idx, status in enumerate([OrderStatus.PENDING, OrderStatus.PAID], start=1):
            shipping_addr = f"Morada de entrega do Bruno #{idx}"
            order, created = Order.objects.get_or_create(
                customer=bruno_customer,
                shipping_address=shipping_addr,
                defaults={"status": status},
            )
            if not created and order.status != status:
                order.status = status
                order.save(update_fields=["status"])
            product = products[(idx * 7) % len(products)]
            OrderItem.objects.get_or_create(
                order=order,
                product=product,
                defaults={"quantity": idx, "unit_price": product.price},
            )
            _seed_payment(
                order,
                PaymentStatus.COMPLETED if status == OrderStatus.PAID else PaymentStatus.PENDING,
                "multibanco",
                f"txn_bruno_{idx:05d}",
                {"seeded": True, "user": "bruno"},
            )

        # Additional orders across other customers
        order_statuses = [
            OrderStatus.PENDING,
            OrderStatus.PAID,
            OrderStatus.SHIPPED,
            OrderStatus.CANCELLED,
        ]
        for i in range(1, num_orders + 1):
            customer = customers[1 + ((i - 1) % (len(customers) - 1))]
            status = order_statuses[(i - 1) % len(order_statuses)]
            # Looked up by its natural key only: a lookup by id=i would grab whatever order
            # owns that id (e.g. one of ana's) and hand it to another customer.
            order = Order.objects.filter(shipping_address=f"Address for order #{i}").first()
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
            _seed_payment(
                order,
                payment_status,
                "stripe",
                f"txn_{i:06d}",
                {"seeded": True, "order_id": order.id},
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

        # Se nenhum cupão estiver em destaque, destaca o BEMVINDO10 por omissão (idempotente)
        if not Coupon.objects.filter(is_featured=True).exists():
            Coupon.objects.filter(code="BEMVINDO10", is_active=True).update(is_featured=True)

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
