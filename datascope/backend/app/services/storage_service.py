"""
Servicio de almacenamiento en MinIO.
Gestiona upload/download de imágenes y PDFs con URLs firmadas.
"""
import io
import uuid
from datetime import timedelta

from minio.error import S3Error

from app.core.storage import BUCKETS, get_minio_client


class StorageService:

    def _client(self):
        return get_minio_client()

    async def upload_image(
        self,
        project_id: uuid.UUID,
        image_id: uuid.UUID,
        file_data: bytes,
        filename: str,
        content_type: str = "image/jpeg",
    ) -> str:
        """
        Sube una imagen a MinIO.
        Clave: projects/{project_id}/images/{image_id}/{filename}
        Devuelve la storage_key.
        """
        storage_key = f"projects/{project_id}/images/{image_id}/{filename}"
        client = self._client()
        client.put_object(
            bucket_name=BUCKETS["images"],
            object_name=storage_key,
            data=io.BytesIO(file_data),
            length=len(file_data),
            content_type=content_type,
        )
        return storage_key

    async def upload_pdf(
        self,
        project_id: uuid.UUID,
        version: int,
        pdf_bytes: bytes,
    ) -> str:
        """
        Sube un PDF generado a MinIO.
        Clave: projects/{project_id}/v{version}/document.pdf
        Devuelve la storage_key.
        """
        storage_key = f"projects/{project_id}/v{version}/document.pdf"
        client = self._client()
        client.put_object(
            bucket_name=BUCKETS["pdfs"],
            object_name=storage_key,
            data=io.BytesIO(pdf_bytes),
            length=len(pdf_bytes),
            content_type="application/pdf",
        )
        return storage_key

    async def get_signed_url(
        self,
        storage_key: str,
        bucket_type: str = "images",
        expires_seconds: int = 3600,
    ) -> str:
        """
        Genera una URL firmada temporal para acceder a un objeto.
        bucket_type: 'images' | 'pdfs'
        """
        client = self._client()
        bucket = BUCKETS.get(bucket_type, BUCKETS["images"])
        url = client.presigned_get_object(
            bucket_name=bucket,
            object_name=storage_key,
            expires=timedelta(seconds=expires_seconds),
        )
        return url

    async def delete_file(self, storage_key: str, bucket_type: str = "images") -> None:
        """Elimina un archivo de MinIO."""
        client = self._client()
        bucket = BUCKETS.get(bucket_type, BUCKETS["images"])
        try:
            client.remove_object(bucket_name=bucket, object_name=storage_key)
        except S3Error:
            pass  # Si ya no existe, no es un error

    async def download_file(self, storage_key: str, bucket_type: str = "pdfs") -> bytes:
        """Descarga un archivo de MinIO y devuelve los bytes."""
        client = self._client()
        bucket = BUCKETS.get(bucket_type, BUCKETS["pdfs"])
        response = client.get_object(bucket_name=bucket, object_name=storage_key)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()


storage_service = StorageService()
