"""
Cifrado simétrico con Fernet para credenciales sensibles almacenadas en BD.
Las claves se descifran SOLO en memoria — nunca se loguean.
"""
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _get_fernet() -> Fernet:
    """Devuelve instancia Fernet. Lanza error claro si la clave no está configurada."""
    if not settings.FERNET_KEY:
        raise RuntimeError(
            "FERNET_KEY no configurada. Genera una con: "
            "python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        )
    return Fernet(settings.FERNET_KEY.encode())


def encrypt(value: str) -> str:
    """Cifra un valor string. Devuelve el token cifrado como string."""
    fernet = _get_fernet()
    return fernet.encrypt(value.encode()).decode()


def decrypt(encrypted_value: str) -> str:
    """Descifra un valor cifrado. Lanza ValueError si el token es inválido."""
    fernet = _get_fernet()
    try:
        return fernet.decrypt(encrypted_value.encode()).decode()
    except InvalidToken as e:
        raise ValueError("No se pudo descifrar el valor — token inválido o clave incorrecta") from e


def encrypt_if_set(value: str | None) -> str | None:
    """Cifra solo si el valor no es None ni vacío."""
    if not value:
        return value
    return encrypt(value)


def decrypt_if_set(value: str | None) -> str | None:
    """Descifra solo si el valor no es None ni vacío."""
    if not value:
        return value
    return decrypt(value)
