"""
Pipeline de imagens de produto (M2) · product image pipeline (M2).

Imagens geradas em memória com Pillow e MEDIA_ROOT temporário por teste
· images generated in memory with Pillow and a per-test temporary MEDIA_ROOT.
"""

from io import BytesIO
from pathlib import Path

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from shop import media
from shop.factories import ProductFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def make_upload(fmt="JPEG", size=(2000, 1000), mode="RGB", color=(200, 30, 30), name=None):
    buffer = BytesIO()
    Image.new(mode, size, color).save(buffer, format=fmt)
    extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif"}[fmt]
    return SimpleUploadedFile(
        name or f"photo.{extension}", buffer.getvalue(), content_type=f"image/{extension}"
    )


def client_for(user=None):
    api = APIClient()
    if user is not None:
        api.force_authenticate(user=user)
    return api


def gestor_client():
    gestor = UserFactory()
    gestor.groups.add(Group.objects.get_or_create(name="gestores")[0])
    return client_for(gestor)


def upload(api, product, file):
    return api.post(f"/api/v1/products/{product.pk}/image/", {"image": file}, format="multipart")


def open_media(root: Path, url: str) -> Image.Image:
    relative = url.split("/media/", 1)[1]
    return Image.open(root / relative)


def test_gestor_upload_generates_resized_webp_derivatives(media_root):
    product = ProductFactory()

    response = upload(gestor_client(), product, make_upload("JPEG", size=(2000, 1000)))

    assert response.status_code == 200
    body = response.json()
    assert body["image_url"].startswith("http://testserver/media/products/")
    assert body["image_url"].endswith(".jpg")
    with open_media(media_root, body["image_webp_url"]) as detail:
        assert detail.format == "WEBP"
        assert detail.size == (1200, 600)
    with open_media(media_root, body["image_thumb_url"]) as thumb:
        assert thumb.format == "WEBP"
        assert thumb.size == (400, 200)


def test_png_transparency_is_kept_in_webp(media_root):
    product = ProductFactory()
    file = make_upload("PNG", size=(600, 600), mode="RGBA", color=(0, 0, 0, 0))

    response = upload(gestor_client(), product, file)

    assert response.status_code == 200
    with open_media(media_root, response.json()["image_webp_url"]) as detail:
        assert detail.format == "WEBP"
        # Mais pequena do que a caixa: nunca amplia · smaller than the box: never upscaled
        assert detail.size == (600, 600)
        assert detail.mode == "RGBA"
        assert detail.getpixel((10, 10))[3] == 0


def test_webp_upload_is_accepted_and_generates_derivatives(media_root):
    product = ProductFactory()
    file = make_upload("WEBP", size=(1600, 800), mode="RGB")

    response = upload(gestor_client(), product, file)

    assert response.status_code == 200
    body = response.json()
    assert body["image_url"].endswith(".webp")
    with open_media(media_root, body["image_webp_url"]) as detail:
        assert detail.format == "WEBP"
        assert detail.size == (1200, 600)
    with open_media(media_root, body["image_thumb_url"]) as thumb:
        assert thumb.format == "WEBP"
        assert thumb.size == (400, 200)


def test_non_image_file_is_rejected_with_problem_details():
    product = ProductFactory()
    fake = SimpleUploadedFile("photo.jpg", b"not really a jpeg", content_type="image/jpeg")

    response = upload(gestor_client(), product, fake)

    assert response.status_code == 400
    body = response.json()
    assert body["type"] == "https://datatracker.ietf.org/doc/html/rfc9457"
    assert body["status"] == 400
    assert any(p["name"] == "image" for p in body["invalid_params"])
    product.refresh_from_db()
    assert not product.image


def test_disallowed_format_and_oversized_file_are_rejected(monkeypatch):
    product = ProductFactory()
    api = gestor_client()

    gif = upload(api, product, make_upload("GIF", size=(50, 50), mode="P", color=1))
    assert gif.status_code == 400
    assert "JPEG, PNG, and WebP" in gif.json()["invalid_params"][0]["reason"]

    monkeypatch.setattr(media, "MAX_UPLOAD_BYTES", 100)
    big = upload(api, product, make_upload("PNG", size=(300, 300), mode="RGB"))
    assert big.status_code == 400
    assert "at most" in big.json()["invalid_params"][0]["reason"]


def test_customer_gets_403_and_anonymous_gets_401():
    product = ProductFactory()

    customer = upload(client_for(UserFactory()), product, make_upload())
    anonymous = upload(client_for(), product, make_upload())

    assert customer.status_code == 403
    assert anonymous.status_code == 401
    product.refresh_from_db()
    assert not product.image


def test_product_without_image_exposes_null_urls():
    ProductFactory()

    response = client_for().get("/api/v1/products/")

    assert response.status_code == 200
    item = response.json()["results"][0]
    assert item["image_url"] is None
    assert item["image_webp_url"] is None
    assert item["image_thumb_url"] is None


def test_reupload_replaces_files_and_deletes_previous(
    media_root, django_capture_on_commit_callbacks
):
    product = ProductFactory()
    api = gestor_client()
    with django_capture_on_commit_callbacks(execute=True):
        first = upload(api, product, make_upload("JPEG")).json()
    old_files = [
        media_root / first[key].split("/media/", 1)[1]
        for key in first
        if key.endswith("_url") and first[key]
    ]
    assert all(path.exists() for path in old_files)

    with django_capture_on_commit_callbacks(execute=True):
        second = upload(api, product, make_upload("PNG", size=(800, 1600))).json()

    assert second["image_url"] != first["image_url"]
    assert second["image_url"].endswith(".png")
    assert not any(path.exists() for path in old_files)
    with open_media(media_root, second["image_webp_url"]) as detail:
        assert detail.size == (600, 1200)


def test_image_urls_cannot_be_set_through_patch():
    """Tentativa de contorno: escrever URLs/ficheiros pelo PATCH · bypass attempt via PATCH."""
    product = ProductFactory()

    response = gestor_client().patch(
        f"/api/v1/products/{product.pk}/",
        {"image_url": "https://evil.example/x.jpg", "image": "products/x.jpg", "name": "Renamed"},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["image_url"] is None
    product.refresh_from_db()
    assert product.name == "Renamed"
    assert not product.image


def test_gestor_can_delete_image(media_root, django_capture_on_commit_callbacks):
    product = ProductFactory()
    api = gestor_client()
    with django_capture_on_commit_callbacks(execute=True):
        upload(api, product, make_upload())
        response = api.delete(f"/api/v1/products/{product.pk}/image/")

    assert response.status_code == 200
    assert response.json()["image_url"] is None
    assert not any(media_root.rglob("*.webp"))


def test_product_admin_auto_generates_webp_and_thumb(media_root):
    """Submeter só `image` no Django Admin gera image_webp e image_thumb automaticamente."""
    from django.contrib.admin.sites import AdminSite
    from django.test import RequestFactory

    from shop.admin import ProductAdmin
    from shop.models import Product

    product = ProductFactory()
    ma = ProductAdmin(Product, AdminSite())
    assert "image_webp" in ma.readonly_fields
    assert "image_thumb" in ma.readonly_fields

    form_cls = ma.get_form(RequestFactory().post("/admin/shop/product/"))
    data = {
        "name": product.name,
        "slug": product.slug,
        "sku": product.sku,
        "description": product.description,
        "price": str(product.price),
        "stock": product.stock,
        "category": product.category_id,
        "is_active": product.is_active,
        "attributes": "{}",
    }
    form = form_cls(data=data, files={"image": make_upload()}, instance=product)
    assert form.is_valid(), form.errors
    obj = form.save(commit=False)
    ma.save_model(RequestFactory().post("/admin/shop/product/"), obj, form, change=True)

    product.refresh_from_db()
    assert product.image.name
    assert product.image_webp.name.endswith(".webp")
    assert product.image_thumb.name.endswith(".webp")
