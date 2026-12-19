"""S3 (MinIO) access. boto3 is blocking, so every call goes through asyncio.to_thread."""

import asyncio
import json
from typing import Any

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.settings import settings

_CONFIG = Config(signature_version="s3v4", s3={"addressing_style": "path"})


def _client(endpoint_url: str) -> Any:
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=_CONFIG,
    )


# Server-side calls use the compose-internal endpoint. Presigning never connects, and a
# SigV4 POST policy signs the policy document, not the host, so the browser-facing
# client only needs to put the public URL in the form action.
_internal = _client(settings.s3_endpoint_url)
_public = _client(settings.s3_public_url)

BUCKET = settings.s3_bucket


class ObjectMissing(Exception):
    pass


async def ensure_bucket(public_prefix: str, temp_prefix: str) -> None:
    """Idempotent: create the bucket, make `public_prefix` world-readable, expire `temp_prefix`."""

    def run() -> None:
        try:
            _internal.head_bucket(Bucket=BUCKET)
        except ClientError:
            _internal.create_bucket(Bucket=BUCKET)
        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{BUCKET}/{public_prefix}*"],
                }
            ],
        }
        _internal.put_bucket_policy(Bucket=BUCKET, Policy=json.dumps(policy))
        _internal.put_bucket_lifecycle_configuration(
            Bucket=BUCKET,
            LifecycleConfiguration={
                "Rules": [
                    {
                        "ID": "expire-tmp-uploads",
                        "Status": "Enabled",
                        "Filter": {"Prefix": temp_prefix},
                        "Expiration": {"Days": 1},
                    }
                ]
            },
        )

    await asyncio.to_thread(run)


async def presign_post(
    key: str, content_type: str, max_bytes: int, expires: int = 300
) -> tuple[str, dict[str, str]]:
    """A POST form the browser sends straight to the bucket. The policy pins the exact
    key and Content-Type and caps the size, which a presigned PUT cannot do."""

    def run() -> dict[str, Any]:
        return _public.generate_presigned_post(
            BUCKET,
            key,
            Fields={"Content-Type": content_type},
            Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, max_bytes]],
            ExpiresIn=expires,
        )

    post = await asyncio.to_thread(run)
    return post["url"], post["fields"]


async def head_object(key: str) -> tuple[str, int]:
    """Return (content_type, size). Raises ObjectMissing if the key does not exist."""

    def run() -> tuple[str, int]:
        try:
            head = _internal.head_object(Bucket=BUCKET, Key=key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                raise ObjectMissing(key) from exc
            raise
        return head["ContentType"], head["ContentLength"]

    return await asyncio.to_thread(run)


async def copy_object(src_key: str, dst_key: str) -> None:
    await asyncio.to_thread(
        _internal.copy_object,
        Bucket=BUCKET,
        Key=dst_key,
        CopySource={"Bucket": BUCKET, "Key": src_key},
    )


async def delete_object(key: str) -> None:
    await asyncio.to_thread(_internal.delete_object, Bucket=BUCKET, Key=key)
