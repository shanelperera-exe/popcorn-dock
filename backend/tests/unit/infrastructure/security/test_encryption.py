"""Tests for Fernet credential encryption and key rotation."""

import pytest
from cryptography.fernet import Fernet

from popcorn_dock.core.exceptions import CredentialDecryptionError
from popcorn_dock.infrastructure.security.encryption import CredentialEncryptor


def test_encrypt_decrypt_round_trip_returns_active_key_version() -> None:
    key = Fernet.generate_key().decode("ascii")
    encryptor = CredentialEncryptor(key, key_version=3)

    encrypted = encryptor.encrypt("provider-secret")

    assert encrypted.key_version == 3
    assert encrypted.ciphertext != "provider-secret"
    assert encryptor.decrypt(encrypted.ciphertext) == "provider-secret"


def test_rotate_reencrypts_old_ciphertext_with_primary_key() -> None:
    old_key = Fernet.generate_key().decode("ascii")
    new_key = Fernet.generate_key().decode("ascii")
    old_ciphertext = CredentialEncryptor(old_key).encrypt("provider-secret").ciphertext
    rotating_encryptor = CredentialEncryptor(
        new_key,
        key_version=2,
        fallback_keys=(old_key,),
    )

    rotated = rotating_encryptor.rotate(old_ciphertext)

    assert rotated.key_version == 2
    assert rotating_encryptor.decrypt(rotated.ciphertext) == "provider-secret"
    assert CredentialEncryptor(new_key).decrypt(rotated.ciphertext) == "provider-secret"


def test_invalid_ciphertext_fails_with_safe_error() -> None:
    encryptor = CredentialEncryptor(Fernet.generate_key().decode("ascii"))

    with pytest.raises(CredentialDecryptionError) as error:
        encryptor.decrypt("not-a-valid-ciphertext")

    assert "not-a-valid-ciphertext" not in str(error.value)


def test_non_utf8_plaintext_fails_with_safe_error() -> None:
    key = Fernet.generate_key()
    ciphertext = Fernet(key).encrypt(b"\xff").decode("ascii")
    encryptor = CredentialEncryptor(key.decode("ascii"))

    with pytest.raises(CredentialDecryptionError):
        encryptor.decrypt(ciphertext)


def test_invalid_ciphertext_cannot_be_rotated() -> None:
    encryptor = CredentialEncryptor(Fernet.generate_key().decode("ascii"))

    with pytest.raises(CredentialDecryptionError):
        encryptor.rotate("not-a-valid-ciphertext")


def test_invalid_key_and_key_version_are_rejected() -> None:
    with pytest.raises(ValueError, match="valid Fernet keys"):
        CredentialEncryptor("invalid-key")

    with pytest.raises(ValueError, match="positive integer"):
        CredentialEncryptor(Fernet.generate_key().decode("ascii"), key_version=0)
