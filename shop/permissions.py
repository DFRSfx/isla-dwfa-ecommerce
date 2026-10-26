from rest_framework.permissions import SAFE_METHODS, BasePermission

GESTORES = "gestores"


def is_gestor(user):
    """O papel é a pertença ao grupo, não um campo no User · the role is group membership."""
    return user.is_authenticated and user.groups.filter(name=GESTORES).exists()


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
