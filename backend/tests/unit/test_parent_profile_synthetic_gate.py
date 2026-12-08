"""Parent profile creation follows the synthetic-profile switches, and stays closed in production."""

from types import SimpleNamespace

from sketch2life.interfaces.http.parent_runtime import get_parent_profile_service


def _enabled(env: str, pilot: bool, staging: bool) -> bool:
    settings = SimpleNamespace(env=env, synthetic_pilot_enabled=pilot, staging_synthetic_profiles_enabled=staging, real_profile_data_enabled=False)
    service = get_parent_profile_service(db=object(), runtime=SimpleNamespace(settings=settings))
    return service._synthetic_enabled


def test_gate():
    assert _enabled("local", True, False) is True
    assert _enabled("test", True, False) is True
    assert _enabled("staging", False, True) is True
    assert _enabled("staging", False, False) is False
    assert _enabled("staging", True, False) is False
    assert _enabled("production", True, True) is False
    assert _enabled("local", False, True) is False
