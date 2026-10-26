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
