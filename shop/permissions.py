from rest_framework.permissions import SAFE_METHODS, BasePermission

GESTORES = "gestores"


def is_gestor(user):
    """
    O papel é a pertença ao grupo, não um campo no User · the role is group membership.
    Guardado no objeto do utilizador: uma query por pedido, não uma por chamada
    · cached on the user object: one query per request, not one per call.
    """
    if not user.is_authenticated:
        return False
    if not hasattr(user, "_is_gestor"):
        user._is_gestor = user.groups.filter(name=GESTORES).exists()
    return user._is_gestor


class IsGestor(BasePermission):
    def has_permission(self, request, view):
        return is_gestor(request.user)


class IsGestorOrReadOnly(BasePermission):
    """
    Catálogo: toda a gente lê (incluindo anónimos — a montra é pública, de propósito),
    só gestores escrevem. · Catalog: everyone reads (anonymous included — the shop window
    is public on purpose), only gestores write.
    """

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return is_gestor(request.user)


class IsOwnerOrGestor(BasePermission):
    """
    Segunda camada, por objeto: corre em retrieve/update/destroy e em ações detail=True
    (pay). A primeira camada é o get_queryset filtrado. · Second, per-object layer.
    """

    def has_object_permission(self, request, view, obj):
        return is_gestor(request.user) or obj.customer.user_id == request.user.id


class IsReviewOwnerOrGestorOrReadOnly(BasePermission):
    """
    Avaliações de produtos (Recurso Membro):
    - Leitura pública (AllowAny) para exibir na montra/catálogo.
    - Criação apenas para clientes autenticados.
    - Alteração e remoção restritas ao próprio autor da avaliação ou a gestores.
    """

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return bool(
            request.user
            and request.user.is_authenticated
            and (is_gestor(request.user) or obj.customer.user_id == request.user.id)
        )


class IsCouponManagerOrEligibleCustomer(BasePermission):
    """
    Regra por objeto no Coupon:
    - Gestores têm controlo total (CRUD).
    - Clientes autenticados podem consultar cupões que já utilizaram nas suas encomendas
      ou validar e consultar cupões elegíveis.
    """

    def has_permission(self, request, view):
        if is_gestor(request.user):
            return True
        if (
            request.method in SAFE_METHODS
            and bool(request.user and request.user.is_authenticated)
            and getattr(view, "action", None) == "retrieve"
        ):
            return True
        return False

    def has_object_permission(self, request, view, obj):
        if is_gestor(request.user):
            return True
        if request.method in SAFE_METHODS and bool(request.user and request.user.is_authenticated):
            try:
                customer = request.user.customer
            except Exception:
                customer = None
            if customer and obj.orders.filter(customer=customer).exists():
                return True
            return obj.is_valid()
        return False
