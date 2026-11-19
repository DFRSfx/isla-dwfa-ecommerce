from django import forms
from django.contrib import admin
from django.core.files.uploadedfile import UploadedFile
from rest_framework.exceptions import ValidationError as DRFValidationError

from .media import clear_product_image, set_product_image, validate_upload
from .models import Category, Coupon, Customer, Order, OrderItem, Payment, Product, Review


class ProductAdminForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = (
            "category",
            "name",
            "slug",
            "sku",
            "description",
            "price",
            "stock",
            "is_active",
            "attributes",
            "image",
        )

    def clean_image(self):
        upload = self.cleaned_data.get("image")
        if isinstance(upload, UploadedFile):
            try:
                validate_upload(upload)
            except DRFValidationError as exc:
                detail = exc.detail
                if isinstance(detail, dict) and "image" in detail:
                    msgs = detail["image"]
                    msg = str(msgs[0]) if isinstance(msgs, list) else str(msgs)
                else:
                    msg = str(detail)
                raise forms.ValidationError(msg) from None
        return upload


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductAdminForm
    list_display = ("name", "category", "price", "stock", "is_active", "created_at")
    search_fields = ("name", "sku", "slug")
    list_filter = ("is_active", "category")
    list_select_related = ("category",)
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("image_webp", "image_thumb")

    def save_model(self, request, obj, form, change):
        if "image" not in form.changed_data:
            super().save_model(request, obj, form, change)
            return

        upload = form.cleaned_data.get("image")
        # Evita gravar o ficheiro cru antes da pipeline gerar image_webp e image_thumb.
        obj.image = Product.objects.get(pk=obj.pk).image if change else None
        super().save_model(request, obj, form, change)

        if isinstance(upload, UploadedFile):
            set_product_image(obj, upload)
        elif not upload:
            clear_product_image(obj)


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
