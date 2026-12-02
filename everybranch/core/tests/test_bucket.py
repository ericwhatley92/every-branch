import pytest
from django.core.management import CommandError, call_command

from everybranch.core.bucket import bucket_options


def test_no_bucket_means_local_files():
    assert bucket_options({}) is None


def test_bucket_files_are_private_and_signed():
    opts = bucket_options(
        {
            "STORAGE_BUCKET": "everybranch-media",
            "STORAGE_ENDPOINT_URL": "https://example.r2.cloudflarestorage.com",
            "STORAGE_REGION": "auto",
        }
    )
    assert opts["bucket_name"] == "everybranch-media"
    assert opts["default_acl"] is None and opts["querystring_auth"] is True
    assert opts["file_overwrite"] is False


def test_check_storage_needs_a_bucket(monkeypatch):
    monkeypatch.delenv("STORAGE_BUCKET", raising=False)
    with pytest.raises(CommandError, match="STORAGE_BUCKET"):
        call_command("check_storage")


def test_check_cache_needs_a_redis_url(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    with pytest.raises(CommandError, match="REDIS_URL"):
        call_command("check_cache")


def test_check_email_lists_missing_settings(monkeypatch):
    for name in ("EMAIL_HOST", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(CommandError, match="EMAIL_HOST"):
        call_command("check_email", to="someone@example.test")
