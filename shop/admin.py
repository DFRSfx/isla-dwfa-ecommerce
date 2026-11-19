from django.contrib import admin

from .models import Category, Coupon, Customer, Order, OrderItem, Payment, Product, Review


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "stock", "is_active", "created_at")
    search_fields = ("name", "sku", "slug")
    list_filter = ("is_active", "category")
    list_select_related = ("category",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "address", "created_at")
    search_fields = ("user__username", "user__email", "phone")
    list_select_related = ("user",)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ("product",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("customer__user__username", "shipping_address")
    list_select_related = ("customer__user",)
    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product", "quantity", "unit_price")
    search_fields = ("order__id", "product__name")
    list_select_related = ("order", "product")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "amount", "status", "provider", "created_at")
    list_filter = ("status", "provider")
    search_fields = ("order__id", "transaction_id")
    list_select_related = ("order",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "customer", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("product__name", "customer__user__username", "title", "comment")
    list_select_related = ("product", "customer__user")


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "discount_percent",
        "is_active",
        "is_featured",
        "valid_from",
        "valid_to",
        "times_used",
        "max_uses",
    )
    list_filter = ("is_active", "is_featured", "valid_from", "valid_to")
    search_fields = ("code",)
