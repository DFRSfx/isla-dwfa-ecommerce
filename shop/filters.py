import django_filters

from .models import Coupon, Order, Product, Review


class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    category = django_filters.NumberFilter(field_name="category__id")
    category_slug = django_filters.CharFilter(field_name="category__slug", lookup_expr="exact")
    is_active = django_filters.BooleanFilter(field_name="is_active")
    in_stock = django_filters.BooleanFilter(method="filter_in_stock")

    class Meta:
        model = Product
        fields = ["category", "category_slug", "min_price", "max_price", "is_active", "in_stock"]

    def filter_in_stock(self, queryset, name, value):
        """?in_stock=true -> stock > 0; ?in_stock=false -> esgotados · sold out."""
        if value is None:
            return queryset
        return queryset.filter(stock__gt=0) if value else queryset.filter(stock__lte=0)


class OrderFilter(django_filters.FilterSet):
    created_after = django_filters.DateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = django_filters.DateTimeFilter(field_name="created_at", lookup_expr="lte")
    status = django_filters.CharFilter(field_name="status")
    customer = django_filters.NumberFilter(field_name="customer__id")

    class Meta:
        model = Order
        fields = ["status", "customer", "created_after", "created_before"]


class ReviewFilter(django_filters.FilterSet):
    product = django_filters.NumberFilter(field_name="product__id")
    customer = django_filters.NumberFilter(field_name="customer__id")
    rating = django_filters.NumberFilter(field_name="rating")
    min_rating = django_filters.NumberFilter(field_name="rating", lookup_expr="gte")
    mine = django_filters.BooleanFilter(method="filter_mine")

    class Meta:
        model = Review
        fields = ["product", "customer", "rating", "min_rating", "mine"]

    def filter_mine(self, queryset, name, value):
        """?mine=true → só as avaliações do utilizador autenticado; anónimo → vazio.

        Usamos `mine` em vez de `customer=<id>` porque a SPA só conhece o id do `User`
        (vem do /api/v1/me/) e não o id do `Customer`. O filtro resolve a ligação
        user→customer no servidor, sem expor IDs internos do modelo Customer.
        """
        if not value:
            return queryset
        request = self.request
        if request is None or not request.user.is_authenticated:
            return queryset.none()
        return queryset.filter(customer__user=request.user)


class CouponFilter(django_filters.FilterSet):
    code = django_filters.CharFilter(field_name="code", lookup_expr="icontains")
    is_active = django_filters.BooleanFilter(field_name="is_active")
    min_discount = django_filters.NumberFilter(field_name="discount_percent", lookup_expr="gte")

    class Meta:
        model = Coupon
        fields = ["code", "is_active", "min_discount"]
