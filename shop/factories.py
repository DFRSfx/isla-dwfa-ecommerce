from decimal import Decimal

import factory

from accounts.factories import UserFactory

from .models import (
    Category,
    Customer,
    Order,
    OrderItem,
    OrderStatus,
    Payment,
    PaymentStatus,
    Product,
)


class CustomerFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Customer
        django_get_or_create = ("user",)

    user = factory.SubFactory(UserFactory)
    phone = factory.Sequence(lambda n: f"+35191{n:07d}")
    address = factory.Faker("street_address")


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category
        django_get_or_create = ("slug",)

    name = factory.Sequence(lambda n: f"Category {n}")
    slug = factory.Sequence(lambda n: f"category-{n}")
    description = factory.Faker("paragraph")


class ProductFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Product
        django_get_or_create = ("sku",)

    category = factory.SubFactory(CategoryFactory)
    name = factory.Sequence(lambda n: f"Product {n}")
    slug = factory.Sequence(lambda n: f"product-{n}")
    sku = factory.Sequence(lambda n: f"SKU-{n:05d}")
    description = factory.Faker("paragraph")
    price = factory.LazyAttribute(lambda o: Decimal("19.99"))
    stock = 50
    is_active = True


class OrderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Order

    customer = factory.SubFactory(CustomerFactory)
    status = OrderStatus.PENDING
    shipping_address = factory.Faker("street_address")


class OrderItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = OrderItem
        django_get_or_create = ("order", "product")

    order = factory.SubFactory(OrderFactory)
    product = factory.SubFactory(ProductFactory)
    quantity = 2
    unit_price = factory.LazyAttribute(lambda o: o.product.price)


class PaymentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Payment
        django_get_or_create = ("order",)

    order = factory.SubFactory(OrderFactory)
    amount = Decimal("39.98")
    status = PaymentStatus.PENDING
    provider = "stripe"
    transaction_id = factory.Sequence(lambda n: f"txn_{n}")
    metadata = factory.LazyFunction(dict)
