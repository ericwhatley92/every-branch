"""Prove the configured bucket works the way EveryBranch needs: private, readable, writable."""

import urllib.error
import urllib.request
import uuid

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from everybranch.core.bucket import bucket_options


def _status(url: str) -> int:
    try:
        with urllib.request.urlopen(url, timeout=20) as response:  # noqa: S310 (our bucket URL)
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code


class Command(BaseCommand):
    help = "Write, read, link-check and delete a test file in the STORAGE_* bucket."

    def handle(self, *args, **options):
        opts = bucket_options()
        if not opts:
            raise CommandError("STORAGE_BUCKET isn't set, so there's no bucket to check.")
        from storages.backends.s3 import S3Storage

        signed = S3Storage(**opts)
        unsigned = S3Storage(**{**opts, "querystring_auth": False})
        name = f"everybranch-check/{uuid.uuid4().hex}.txt"
        self.stdout.write(f"Bucket:    {opts['bucket_name']} at {opts['endpoint_url'] or 'AWS S3'}")

        from botocore.exceptions import BotoCoreError, ClientError

        try:
            saved = signed.save(name, ContentFile(b"EveryBranch storage check"))
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "error")
            hints = {
                "AccessDenied": "the key can't write here. Give it Object Read & Write on this "
                "bucket (on R2, create a new token with that permission).",
                "NoSuchBucket": "no bucket by that name; check STORAGE_BUCKET.",
                "InvalidAccessKeyId": "the access key ID isn't recognised; check it.",
                "SignatureDoesNotMatch": "the secret doesn't match the key ID; copy it again.",
            }
            hint = hints.get(code, exc)
            raise CommandError(f"Writing a test file failed ({code}): {hint}") from exc
        except BotoCoreError as exc:
            raise CommandError(f"Couldn't reach the bucket: {exc}") from exc
        try:
            with signed.open(saved) as handle:
                if handle.read() != b"EveryBranch storage check":
                    raise CommandError("The file read back doesn't match what was written.")
            self.stdout.write("Write/read: passed")

            signed_status = _status(signed.url(saved))
            self.stdout.write(f"Signed link: HTTP {signed_status} (should be 200)")
            public_status = _status(unsigned.url(saved))
            self.stdout.write(f"Plain link:  HTTP {public_status} (should be refused: 400/401/403)")
            if signed_status != 200:
                raise CommandError("Signed links don't work; check the key and endpoint.")
            if public_status == 200:
                raise CommandError(
                    "The bucket is PUBLIC: anyone with a link can read family files. "
                    "Turn off public access before using it."
                )
        finally:
            signed.delete(saved)
        if signed.exists(saved):
            raise CommandError(f"The test file {saved} couldn't be deleted.")
        self.stdout.write(self.style.SUCCESS("Storage check passed (test file deleted)."))
