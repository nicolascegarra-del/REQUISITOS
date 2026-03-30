"""
Cliente MinIO — configuración y creación automática de buckets en startup.
"""
import logging
from minio import Minio
from minio.error import S3Error
from app.core.config import settings

logger = logging.getLogger(__name__)

BUCKETS = {
    "images": "datascope-images",
    "pdfs": "datascope-pdfs",
}


def get_minio_client() -> Minio:
    return Minio(
        endpoint=settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_SECURE,
    )


async def ensure_buckets() -> None:
    """Crea los buckets necesarios si no existen. Se llama en startup."""
    client = get_minio_client()
    for name, bucket in BUCKETS.items():
        try:
            if not client.bucket_exists(bucket):
                client.make_bucket(bucket)
                logger.info("Bucket '%s' creado", bucket)
            else:
                logger.debug("Bucket '%s' ya existe", bucket)
        except S3Error as e:
            logger.error("Error creando bucket '%s': %s", bucket, e)
