"""
Servicio de email dinámico — lee configuración de la BD en cada envío.
Si no hay config activa, registra AuditLog y continúa sin lanzar excepción.

En la TAREA 1.8 se implementa la lógica completa (Resend + SMTP).
Por ahora, implementación funcional básica que lee de variables de entorno
como fallback hasta que el superadmin configure desde el panel.
"""
import logging
from typing import Any

logger = logging.getLogger(__name__)

# Plantillas de email — textos básicos (en TAREA 1.8 se añaden plantillas HTML completas)
EMAIL_TEMPLATES: dict[str, dict[str, str]] = {
    "verify_email": {
        "subject": "Verifica tu email en DataScope",
        "body": "Hola {name}, verifica tu email: {base_url}/verify-email?token={token}",
    },
    "password_reset": {
        "subject": "Recuperación de contraseña — DataScope",
        "body": "Hola {name}, restablece tu contraseña: {base_url}/reset-password?token={token}",
    },
    "password_changed": {
        "subject": "Contraseña actualizada — DataScope",
        "body": "Hola {name}, tu contraseña ha sido actualizada correctamente.",
    },
    "invitation": {
        "subject": "Te han invitado a un proyecto en DataScope",
        "body": "Hola, has sido invitado al proyecto '{project_name}': {base_url}/invite/{token}",
    },
    "doc_ready": {
        "subject": "Tu documento está listo para revisar — DataScope",
        "body": "Hola {name}, el documento v{version} del proyecto '{project_name}' está listo para revisar: {base_url}/dashboard",
    },
    "doc_approved": {
        "subject": "Documento aprobado — DataScope",
        "body": "Hola {name}, el cliente ha aprobado el documento v{version} del proyecto '{project_name}'.",
    },
    "doc_rejected": {
        "subject": "El cliente ha solicitado cambios — DataScope",
        "body": "Hola {name}, el cliente ha solicitado cambios en el documento del proyecto '{project_name}'. Motivo: {reason}",
    },
    "comment_added": {
        "subject": "Nuevo comentario en tu proyecto — DataScope",
        "body": "Hola {name}, {commenter_name} ha añadido un comentario en la sección '{section_key}' del proyecto '{project_name}': {base_url}/dashboard",
    },
}


class EmailService:
    """
    Fachada que decide en tiempo de ejecución qué proveedor usar.
    Si no hay config activa → silencia el envío y loguea la omisión.
    """

    async def send(
        self,
        to: str,
        template: str,
        context: dict[str, Any],
        db=None,  # Sesión de BD opcional para leer EmailConfig
    ) -> bool:
        """
        Envía un email usando la plantilla indicada.
        Devuelve True si se envió, False si se omitió.
        """
        from app.core.config import settings

        tmpl = EMAIL_TEMPLATES.get(template)
        if not tmpl:
            logger.warning("Plantilla de email desconocida: %s", template)
            return False

        base_url = "http://localhost:3000"  # Se sobrescribirá desde config en 1.8
        full_context = {"base_url": base_url, **context}

        try:
            subject = tmpl["subject"].format(**full_context)
            body = tmpl["body"].format(**full_context)
        except KeyError as e:
            logger.error("Falta variable en plantilla '%s': %s", template, e)
            return False

        # Intentar envío real si hay proveedor configurado
        if settings.RESEND_API_KEY:
            return await self._send_resend(to, subject, body, settings)
        elif settings.SMTP_HOST:
            return await self._send_smtp(to, subject, body, settings)
        else:
            # Sin config → loguear omisión (no lanzar excepción)
            logger.info(
                "email.skipped — Sin proveedor configurado. Para: %s | Plantilla: %s",
                to,
                template,
            )
            # En desarrollo, logueamos el contenido para facilitar testing
            if settings.DEBUG:
                logger.debug("Email simulado → %s\nAsunto: %s\n%s", to, subject, body)
            return False

    async def _send_resend(self, to: str, subject: str, body: str, settings) -> bool:
        try:
            import resend
            resend.api_key = settings.RESEND_API_KEY
            resend.Emails.send({
                "from": f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>",
                "to": [to],
                "subject": subject,
                "text": body,
            })
            logger.info("email.sent via Resend → %s | %s", to, subject)
            return True
        except Exception as e:
            logger.error("Error enviando email via Resend: %s", e)
            return False

    async def _send_smtp(self, to: str, subject: str, body: str, settings) -> bool:
        try:
            import aiosmtplib
            from email.message import EmailMessage

            msg = EmailMessage()
            msg["From"] = f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>"
            msg["To"] = to
            msg["Subject"] = subject
            msg.set_content(body)

            await aiosmtplib.send(
                msg,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER or None,
                password=settings.SMTP_PASSWORD or None,
                start_tls=True,
            )
            logger.info("email.sent via SMTP → %s | %s", to, subject)
            return True
        except Exception as e:
            logger.error("Error enviando email via SMTP: %s", e)
            return False


email_service = EmailService()
