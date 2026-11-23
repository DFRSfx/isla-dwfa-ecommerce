import django_filters
from rest_framework.exceptions import ValidationError

from .models import Coupon, Order, Product, Review


class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    category = django_filters.NumberFilter(field_name="category__id")
    category_slug = django_filters.CharFilter(field_name="category__slug", lookup_expr="exact")
    is_active = django_filters.BooleanFilter(field_name="is_active")
    in_stock = django_filters.BooleanFilter(method="filter_in_stock")
    attr = django_filters.CharFilter(method="filter_attr")
    has_attr = django_filters.CharFilter(method="filter_has_attr")

    class Meta:
        model = Product
        fields = [
            "category",
            "category_slug",
            "min_price",
            "max_price",
            "is_active",
            "in_stock",
            "attr",
            "has_attr",
        ]

    def filter_in_stock(self, queryset, name, value):
        """?in_stock=true -> stock > 0; ?in_stock=false -> esgotados · sold out."""
        if value is None:
            return queryset
        return queryset.filter(stock__gt=0) if value else queryset.filter(stock__lte=0)

    def filter_attr(self, queryset, name, value):
        """?attr=Cor:Preto (repetível: ?attr=Cor:Preto&attr=Corte:Slim).

        Traduz para `attributes__contains={...}` (operador `@>` do PostgreSQL),
        que utiliza o índice GIN `shop_prod_attrs_gin_idx`.
        """
        raw_values = (
            self.request.query_params.getlist("attr")
            if self.request is not None and hasattr(self.request, "query_params")
            else [value]
        )
        pairs: dict[str, str] = {}
        for raw in raw_values:
            if not raw:
                continue
            if ":" not in raw:
                raise ValidationError({"attr": "Use o formato chave:valor (ex.: Cor:Preto)."})
            key, val = raw.split(":", 1)
            key, val = key.strip(), val.strip()
            if not key or not val:
                raise ValidationError({"attr": "Use o formato chave:valor (ex.: Cor:Preto)."})
            pairs[key] = val
        if not pairs:
            return queryset
        return queryset.filter(attributes__contains=pairs)

    def filter_has_attr(self, queryset, name, value):
        """?has_attr=Material -> produtos que têm essa chave em `attributes` (operador `?`)."""
        key = (value or "").strip()
        if not key:
            return queryset
        return queryset.filter(attributes__has_key=key)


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
