import pytest
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from core.models import AuditLog
from shop.factories import (
    CustomerFactory,
    OrderFactory,
    OrderItemFactory,
    ProductFactory,
    ReviewFactory,
)
from shop.models import OrderStatus, Review


def client_for(user):
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def gestor_client():
    gestor = UserFactory()
    gestor.groups.add(Group.objects.get(name="gestores"))
    return client_for(gestor)


@pytest.mark.django_db
def test_review_list_is_public_and_filterable():
    """
    Test 1 (Lista):
    GET /api/v1/reviews/ é público (AllowAny), paginado e filtrável por rating e produto.
    """
    product = ProductFactory.create()
    customer = CustomerFactory.create()
    ReviewFactory.create_batch(5, product=product)

    client = APIClient()  # anónimo
    response = client.get("/api/v1/reviews/")
    assert response.status_code == 200
    body = response.json()
    assert "results" in body
    assert body["count"] == 5

    # Filtragem por rating
    ReviewFactory.create(customer=customer, product=ProductFactory.create(), rating=1)
    response_filter = client.get("/api/v1/reviews/?rating=1")
    assert response_filter.status_code == 200
    assert response_filter.json()["count"] == 1


@pytest.mark.django_db
def test_customer_can_create_review_for_purchased_product():
    """
    Test 2 (Criação):
    Cliente autenticado que comprou o produto (encomenda PAID/SHIPPED) consegue criar avaliação.
    """
    customer = CustomerFactory.create()
    product = ProductFactory.create()

    # Cria encomenda paga para satisfazer a regra de compra verificada
    order = OrderFactory.create(customer=customer, status=OrderStatus.PAID)
    OrderItemFactory.create(order=order, product=product)

    client = client_for(customer.user)
    response = client.post(
        "/api/v1/reviews/",
        {
            "product": product.id,
            "rating": 5,
            "title": "Adorei este produto",
            "comment": "Qualidade espetacular, super recomendo!",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["rating"] == 5
    assert data["customer"] == customer.id
    assert data["product"] == product.id
    assert Review.objects.filter(customer=customer, product=product).exists()


@pytest.mark.django_db
def test_customer_cannot_review_unpurchased_or_duplicate():
    """
    Test 3 (Regras de Negócio):
    - Rejeita avaliação se o cliente não tiver encomenda concluída do produto.
    - Rejeita avaliação duplicada no mesmo produto pelo mesmo cliente.
    """
    customer = CustomerFactory.create()
    product = ProductFactory.create()
    client = client_for(customer.user)

    # 1. Sem compra concluída -> 400
    response_no_purchase = client.post(
        "/api/v1/reviews/",
        {"product": product.id, "rating": 5, "title": "Tentativa sem compra"},
    )
    assert response_no_purchase.status_code == 400
    assert "purchased" in str(response_no_purchase.json())

    # Criar encomenda paga
    order = OrderFactory.create(customer=customer, status=OrderStatus.PAID)
    OrderItemFactory.create(order=order, product=product)

    # Primeira avaliação -> 201
    resp1 = client.post(
        "/api/v1/reviews/",
        {"product": product.id, "rating": 4, "title": "Primeira avaliação"},
    )
    assert resp1.status_code == 201

    # Segunda avaliação para o mesmo produto -> 400
    resp2 = client.post(
        "/api/v1/reviews/",
        {"product": product.id, "rating": 5, "title": "Segunda avaliação repetida"},
    )
    assert resp2.status_code == 400
    assert "already reviewed" in str(resp2.json())


@pytest.mark.django_db
def test_review_rating_validation_limits():
    """
    Test 3b (Validação de limites):
    Rating tem de estar entre 1 e 5 estrelas.
    """
    customer = CustomerFactory.create()
    product = ProductFactory.create()
    order = OrderFactory.create(customer=customer, status=OrderStatus.SHIPPED)
    OrderItemFactory.create(order=order, product=product)

    client = client_for(customer.user)
    response_zero = client.post("/api/v1/reviews/", {"product": product.id, "rating": 0})
    assert response_zero.status_code == 400

    response_six = client.post("/api/v1/reviews/", {"product": product.id, "rating": 6})
    assert response_six.status_code == 400


@pytest.mark.django_db
def test_review_authorization_update_and_delete():
    """
    Test 4 (Autorização por Objeto e Papel):
    - O autor pode atualizar e apagar a sua avaliação (200 / 204).
    - Outro cliente recebe 403 Forbidden ao tentar modificar ou apagar.
    - O gestor pode apagar qualquer avaliação (moderação) -> 204.
    """
    author = CustomerFactory.create()
    other_customer = CustomerFactory.create()
    product = ProductFactory.create()

    review = ReviewFactory.create(customer=author, product=product, rating=4, title="Original")

    # Outro cliente tenta atualizar -> 403
    other_client = client_for(other_customer.user)
    resp_other_patch = other_client.patch(f"/api/v1/reviews/{review.id}/", {"rating": 1})
    assert resp_other_patch.status_code == 403

    # Outro cliente tenta apagar -> 403
    resp_other_delete = other_client.delete(f"/api/v1/reviews/{review.id}/")
    assert resp_other_delete.status_code == 403

    # Autor atualiza -> 200
    author_client = client_for(author.user)
    resp_author_patch = author_client.patch(
        f"/api/v1/reviews/{review.id}/", {"title": "Título Atualizado"}
    )
    assert resp_author_patch.status_code == 200
    assert resp_author_patch.json()["title"] == "Título Atualizado"

    # Correção M1: Autor tenta contornar a regra de compra mudando o 'product' no PATCH -> 400
    unpurchased_product = ProductFactory.create()
    resp_tamper_product = author_client.patch(
        f"/api/v1/reviews/{review.id}/", {"product": unpurchased_product.id}
    )
    assert resp_tamper_product.status_code == 400
    assert "cannot be changed" in str(resp_tamper_product.json())

    # Gestor modera e apaga -> 204
    g_client = gestor_client()
    resp_gestor_delete = g_client.delete(f"/api/v1/reviews/{review.id}/")
    assert resp_gestor_delete.status_code == 204
    assert not Review.objects.filter(id=review.id).exists()


@pytest.mark.django_db
def test_mine_filter_returns_only_own_reviews():
    """
    Test 5 (?mine=true — filtro do ecrã "As minhas avaliações"):
    ?mine=true devolve só as avaliações do utilizador autenticado.
    Avaliações de outros clientes não aparecem na lista.
    """
    customer_a = CustomerFactory.create()
    customer_b = CustomerFactory.create()
    product = ProductFactory.create()

    review_a = ReviewFactory.create(customer=customer_a, product=product, rating=4)
    ReviewFactory.create(customer=customer_b, product=ProductFactory.create(), rating=5)

    client = client_for(customer_a.user)
    response = client.get("/api/v1/reviews/?mine=true")
    assert response.status_code == 200
    body = response.json()
    ids = [r["id"] for r in body["results"]]
    assert review_a.id in ids
    assert all(r["customer"] == customer_a.id for r in body["results"])


@pytest.mark.django_db
def test_mine_filter_anonymous_returns_empty():
    """
    Test 6 (?mine=true anónimo):
    Um utilizador anónimo com ?mine=true recebe lista vazia (não 401).
    O endpoint de reviews é público (AllowAny); o filtro simplesmente devolve vazio.
    """
    ReviewFactory.create_batch(3)
    client = APIClient()  # anónimo
    response = client.get("/api/v1/reviews/?mine=true")
    assert response.status_code == 200
    assert response.json()["count"] == 0


@pytest.mark.django_db
def test_without_mine_filter_list_is_public():
    """
    Test 7 (sem ?mine, lista pública):
    Sem o parâmetro mine, a lista continua pública e devolve todas as avaliações.
    """
    ReviewFactory.create_batch(4)
    client = APIClient()  # anónimo
    response = client.get("/api/v1/reviews/")
    assert response.status_code == 200
    assert response.json()["count"] == 4


@pytest.mark.django_db
def test_customer_cannot_review_pending_or_cancelled_order():
    """
    Test 8 (Estado de encomenda não concluída):
    Apenas encomendas concluídas (PAID ou SHIPPED) permitem avaliar.
    Encomendas PENDING ou CANCELLED não satisfazem a regra de compra verificada (400).
    """
    customer = CustomerFactory.create()
    client = client_for(customer.user)

    # 1. Encomenda PENDING -> 400
    product_pending = ProductFactory.create()
    order_pending = OrderFactory.create(customer=customer, status=OrderStatus.PENDING)
    OrderItemFactory.create(order=order_pending, product=product_pending)

    resp_pending = client.post(
        "/api/v1/reviews/",
        {"product": product_pending.id, "rating": 5, "title": "Tentativa pendente"},
    )
    assert resp_pending.status_code == 400
    assert "purchased" in str(resp_pending.json())

    # 2. Encomenda CANCELLED -> 400
    product_cancelled = ProductFactory.create()
    order_cancelled = OrderFactory.create(customer=customer, status=OrderStatus.CANCELLED)
    OrderItemFactory.create(order=order_cancelled, product=product_cancelled)

    resp_cancelled = client.post(
        "/api/v1/reviews/",
        {"product": product_cancelled.id, "rating": 5, "title": "Tentativa cancelada"},
    )
    assert resp_cancelled.status_code == 400
    assert "purchased" in str(resp_cancelled.json())


@pytest.mark.django_db
def test_anonymous_user_cannot_create_update_or_delete_review():
    """
    Test 9 (Utilizador anónimo nos endpoints de escrita):
    Anónimos só têm permissão de leitura (AllowAny no GET).
    POST, PATCH e DELETE exigem autenticação e devolvem 401 Unauthorized.
    """
    client = APIClient()  # anónimo
    review = ReviewFactory.create()

    # POST anónimo -> 401
    resp_post = client.post(
        "/api/v1/reviews/",
        {"product": review.product_id, "rating": 5, "title": "Anónimo"},
    )
    assert resp_post.status_code == 401

    # PATCH anónimo -> 401
    resp_patch = client.patch(
        f"/api/v1/reviews/{review.id}/",
        {"rating": 1},
    )
    assert resp_patch.status_code == 401

    # DELETE anónimo -> 401
    resp_delete = client.delete(f"/api/v1/reviews/{review.id}/")
    assert resp_delete.status_code == 401


@pytest.mark.django_db
def test_review_creation_and_deletion_logged_in_audit_log():
    """
    Test 10 (Compliance & AuditLog):
    A criação (review.created) e eliminação (review.deleted) de avaliações
    são registadas de forma atómica e imutável no AuditLog do sistema.
    """
    customer = CustomerFactory.create()
    product = ProductFactory.create()
    order = OrderFactory.create(customer=customer, status=OrderStatus.PAID)
    OrderItemFactory.create(order=order, product=product)

    client = client_for(customer.user)
    resp_create = client.post(
        "/api/v1/reviews/",
        {"product": product.id, "rating": 5, "title": "Audit Test"},
    )
    assert resp_create.status_code == 201
    review_id = resp_create.json()["id"]

    # Verifica registo de criação no AuditLog
    log_created = AuditLog.objects.filter(
        action="review.created",
        resource_type="Review",
        resource_id=str(review_id),
        user=customer.user,
    ).first()
    assert log_created is not None
    assert log_created.details["product_id"] == product.id
    assert log_created.details["rating"] == 5

    # Eliminação pelo autor
    resp_delete = client.delete(f"/api/v1/reviews/{review_id}/")
    assert resp_delete.status_code == 204

    # Verifica registo de eliminação no AuditLog
    log_deleted = AuditLog.objects.filter(
        action="review.deleted",
        resource_type="Review",
        resource_id=str(review_id),
        user=customer.user,
    ).first()
    assert log_deleted is not None
