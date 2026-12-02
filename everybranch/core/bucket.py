"""Settings for the private S3-compatible bucket (Cloudflare R2, AWS S3, ...).

Plain Python with no Django imports, so production settings and the check_storage command
build the bucket connection the same way.
"""

import os


def bucket_options(environ=os.environ) -> dict | None:
    """django-storages S3 options from STORAGE_* variables, or None if no bucket is set."""
    bucket = environ.get("STORAGE_BUCKET", "")
    if not bucket:
        return None
    return {
        "bucket_name": bucket,
        "endpoint_url": environ.get("STORAGE_ENDPOINT_URL") or None,
        "access_key": environ.get("STORAGE_ACCESS_KEY_ID", ""),
        "secret_key": environ.get("STORAGE_SECRET_ACCESS_KEY", ""),
        "region_name": environ.get("STORAGE_REGION") or None,
        "default_acl": None,  # objects are never public
        "querystring_auth": True,  # links are signed and expire
        "file_overwrite": False,
    }
