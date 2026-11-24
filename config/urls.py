from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.views import LogoutView, MeView, ThrottledTokenObtainPairView
from core.views import AuditLogViewSet, health
from shop.views import (
    CategoryViewSet,
    CouponViewSet,
    CustomerViewSet,
    OrderItemViewSet,
    OrdersReportView,
    OrderViewSet,
    PaymentViewSet,
    ProductViewSet,
    ReviewViewSet,
    TaskStatusView,
)
from shop.views_summary import summary_async, summary_sync

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("products", ProductViewSet, basename="product")
router.register("customers", CustomerViewSet, basename="customer")
router.register("orders", OrderViewSet, basename="order")
router.register("order-items", OrderItemViewSet, basename="orderitem")
router.register("payments", PaymentViewSet, basename="payment")
router.register("reviews", ReviewViewSet, basename="review")
router.register("coupons", CouponViewSet, basename="coupon")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")

urlpatterns = [
    path("", RedirectView.as_view(url="/api/docs/", permanent=False)),
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/v1/auth/token/", ThrottledTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/v1/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/v1/auth/logout/", LogoutView.as_view(), name="logout"),
    path("api/v1/me/", MeView.as_view(), name="me"),
    path("api/v1/reports/orders/", OrdersReportView.as_view(), name="orders-report"),
    path("api/v1/tasks/<str:task_id>/", TaskStatusView.as_view(), name="task-status"),
    # Uma variante por processo, escolhida por SUMMARY_MODE (research/)
    # One variant per process, picked by SUMMARY_MODE (research/)
    path(
        "api/v1/products/<int:pk>/summary/",
        summary_async if settings.SUMMARY_MODE == "async" else summary_sync,
        name="product-summary",
    ),
    path("api/v1/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]

# Media em desenvolvimento (static() devolve [] com DEBUG=False) · dev-only media serving
# (static() returns [] when DEBUG=False)
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
