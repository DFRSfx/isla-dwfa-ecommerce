import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    """
    O throttling (anon/user/auth) guarda contadores na cache; cada teste começa do zero
    para que a ordem dos testes não produza 429. · Throttling keeps counters in the cache;
    every test starts from zero so test order never produces a 429.
    """
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """
    Os testes `transaction=True` (concorrência) fazem flush no fim e apagam o grupo
    `gestores` criado pela migração de dados; com `--reuse-db` a execução seguinte
    começava sem ele. · Transactional tests flush the DB on teardown, wiping the
    `gestores` group seeded by a data migration; with `--reuse-db` the next run
    started without it.
    """
    from django.contrib.auth.models import Group

    with django_db_blocker.unblock():
        Group.objects.get_or_create(name="gestores")
