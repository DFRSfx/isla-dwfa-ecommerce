"""
Contrato com a SPA (M2 · ponto 2): o que a SPA usa tem de estar no OpenAPI, para os tipos
do frontend serem todos gerados e nenhum escrito à mão.
"""

import pytest
from django.contrib.auth.models import Group
from drf_spectacular.generators import SchemaGenerator
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from shop.factories import ProductFactory


@pytest.fixture
def schema():
    return SchemaGenerator().get_schema(request=None, public=True)


def test_openapi_declares_the_rfc9457_problem_envelope(schema):
    problem = schema["components"]["schemas"]["Problem"]
    assert {"type", "title", "status", "detail", "instance", "invalid_params"} <= set(
        problem["properties"]
    )


def test_openapi_declares_the_coupon_validate_response(schema):
    ok = schema["paths"]["/api/v1/coupons/validate/"]["post"]["responses"]["200"]
    ref = ok["content"]["application/json"]["schema"]["$ref"]
    fields = schema["components"]["schemas"][ref.rsplit("/", 1)[-1]]["properties"]
    assert {"valid", "id", "code", "discount_percent", "valid_until"} <= set(fields)


@pytest.mark.django_db
def test_product_exposes_its_attributes():
    product = ProductFactory(attributes={"material": "linho", "cor": "cru"})

    response = APIClient().get(f"/api/v1/products/{product.pk}/")

    assert response.status_code == 200
    assert response.data["attributes"] == {"material": "linho", "cor": "cru"}


@pytest.mark.django_db
def test_product_attributes_must_be_a_flat_object():
    gestor = UserFactory()
    gestor.groups.add(Group.objects.get(name="gestores"))
    api = APIClient()
    api.force_authenticate(user=gestor)
    product = ProductFactory()

    nested = api.patch(
        f"/api/v1/products/{product.pk}/", {"attributes": {"cor": {"x": 1}}}, format="json"
    )
    not_object = api.patch(f"/api/v1/products/{product.pk}/", {"attributes": ["a"]}, format="json")
    ok = api.patch(
        f"/api/v1/products/{product.pk}/", {"attributes": {"tamanho": "M"}}, format="json"
    )

    assert nested.status_code == 400 and "attributes" in nested.data
    assert not_object.status_code == 400 and "attributes" in not_object.data
    assert ok.status_code == 200 and ok.data["attributes"] == {"tamanho": "M"}
