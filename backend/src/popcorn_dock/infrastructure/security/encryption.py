"""Authenticated encryption for credentials stored by the application."""

from collections.abc import Sequence
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from popcorn_dock.core.exceptions import CredentialDecryptionError


@dataclass(frozen=True, slots=True)
class EncryptedCredential:
    """Ciphertext plus the active key version required for persistence."""

    ciphertext: str
    key_version: int


class CredentialEncryptor:
    """Encrypt credentials with Fernet and decrypt across a rotating key set."""

    def __init__(
        self,
        primary_key: str,
        *,
        key_version: int = 1,
        fallback_keys: Sequence[str] = (),
    ) -> None:
        if key_version < 1:
            raise ValueError("key_version must be a positive integer")

        try:
            fernets = [Fernet(key.encode("ascii")) for key in (primary_key, *fallback_keys)]
        except (UnicodeEncodeError, ValueError) as exc:
            raise ValueError("All encryption keys must be valid Fernet keys") from exc

        self._fernet = MultiFernet(fernets)
        self._key_version = key_version

    def encrypt(self, plaintext: str) -> EncryptedCredential:
        """Encrypt UTF-8 text with the primary key."""

        ciphertext = self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")
        return EncryptedCredential(ciphertext=ciphertext, key_version=self._key_version)

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a token using the active or any configured fallback key."""

        try:
            plaintext = self._fernet.decrypt(ciphertext.encode("ascii"))
            return plaintext.decode("utf-8")
        except (InvalidToken, UnicodeDecodeError, UnicodeEncodeError) as exc:
            raise CredentialDecryptionError() from exc

    def rotate(self, ciphertext: str) -> EncryptedCredential:
        """Re-encrypt a token with the primary key while preserving its plaintext."""

        try:
            rotated = self._fernet.rotate(ciphertext.encode("ascii")).decode("ascii")
        except (InvalidToken, UnicodeEncodeError) as exc:
            raise CredentialDecryptionError() from exc
        return EncryptedCredential(ciphertext=rotated, key_version=self._key_version)
