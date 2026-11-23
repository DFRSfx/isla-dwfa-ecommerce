import json

import pytest
from django.db import connection, transaction
from rest_framework.test import APIClient

from shop.factories import ProductFactory
from shop.models import Product

pytestmark = pytest.mark.django_db


def _requires_postgres():
    if connection.vendor != "postgresql":
        pytest.skip("JSONB @> containment and GIN index require PostgreSQL")


def test_attr_filter_single_pair():
    """?attr=Cor:Preto filtra por contenção JSONB (@>) em Product.attributes."""
    _requires_postgres()
    p_match = ProductFactory(attributes={"Cor": "Preto", "Material": "Linho"})
    ProductFactory(attributes={"Cor": "Cru", "Material": "Linho"})
    ProductFactory(attributes={})

    response = APIClient().get("/api/v1/products/?attr=Cor:Preto")
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["results"]]
    assert ids == [p_match.id]


def test_attr_filter_multiple_pairs_uses_and_containment():
    """Vários ?attr= combinam num único @> (AND): ambos os pares têm de existir."""
    _requires_postgres()
    p_both = ProductFactory(attributes={"Cor": "Preto", "Corte": "Slim", "Material": "Linho"})
    ProductFactory(attributes={"Cor": "Preto", "Corte": "Regular"})
    ProductFactory(attributes={"Cor": "Cru", "Corte": "Slim"})

    response = APIClient().get("/api/v1/products/?attr=Cor:Preto&attr=Corte:Slim")
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["results"]]
    assert ids == [p_both.id]


def test_attr_filter_no_match_returns_empty():
    _requires_postgres()
    ProductFactory(attributes={"Cor": "Preto"})

    response = APIClient().get("/api/v1/products/?attr=Cor:Roxo")
    assert response.status_code == 200
    assert response.json()["count"] == 0


@pytest.mark.parametrize("bad_value", ["sem_dois_pontos", ":valor", "chave:", ":"])
def test_attr_filter_malformed_returns_400_rfc9457(bad_value):
    """Parâmetro ?attr malformado devolve 400 RFC 9457 com invalid_params em attr."""
    response = APIClient().get(f"/api/v1/products/?attr={bad_value}")
    assert response.status_code == 400
    assert response["Content-Type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 400
    assert any(p["name"] == "attr" for p in body["invalid_params"])


def test_has_attr_filter_uses_has_key():
    """?has_attr=Material devolve só produtos que têm essa chave (operador ?)."""
    p_with = ProductFactory(attributes={"Material": "Lã merino"})
    ProductFactory(attributes={"Cor": "Preto"})
    ProductFactory(attributes={})

    response = APIClient().get("/api/v1/products/?has_attr=Material")
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["results"]]
    assert ids == [p_with.id]


def test_gin_index_exists_and_is_used_by_planner():
    """Confirma que shop_prod_attrs_gin_idx existe no PostgreSQL e é usado pelo planner."""
    _requires_postgres()
    ProductFactory.create_batch(5, attributes={"Cor": "Preto", "Corte": "Slim"})
    ProductFactory.create_batch(5, attributes={"Cor": "Cru", "Corte": "Regular"})

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT indexdef
            FROM pg_indexes
            WHERE tablename = %s AND indexname = %s
            """,
            [Product._meta.db_table, "shop_prod_attrs_gin_idx"],
        )
        row = cursor.fetchone()
    assert row is not None, "Índice GIN shop_prod_attrs_gin_idx não foi criado na BD"
    assert "USING gin" in row[0]

    # Com enable_seqscan = off numa transação local, o PostgreSQL escolhe o índice GIN
    # mesmo com poucas linhas na tabela de testes.
    qs = Product.objects.filter(attributes__contains={"Cor": "Preto"})
    sql, params = qs.query.sql_with_params()
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL enable_seqscan = off")
        cursor.execute(f"EXPLAIN (FORMAT JSON) {sql}", params)
        plan_json = json.dumps(cursor.fetchone()[0])

    assert "shop_prod_attrs_gin_idx" in plan_json
