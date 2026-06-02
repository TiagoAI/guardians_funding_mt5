#!/usr/bin/env python3
"""
AUTRADE Security Utilities
==========================

Utilities for secure handling of sensitive data like passwords and API keys.
"""

import os
import base64
import json
from cryptography.fernet import Fernet
from typing import Dict, Any, Optional
import hashlib

class CredentialManager:
    """Manages encryption and decryption of sensitive credentials."""

    def __init__(self, key_file: str = "data/.credential_key"):
        """
        Initialize credential manager.

        Args:
            key_file: Path to store the encryption key
        """
        self.key_file = key_file
        self._ensure_key_exists()
        self.cipher = Fernet(self._load_key())

    def _ensure_key_exists(self):
        """Ensure encryption key exists, create if not."""
        if not os.path.exists(self.key_file):
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.key_file), exist_ok=True)

            # Generate new key
            key = Fernet.generate_key()

            # Save key to file with restricted permissions
            with open(self.key_file, 'wb') as f:
                f.write(key)

            # Set file permissions (read-only for owner)
            if os.name != 'nt':  # Unix/Linux
                os.chmod(self.key_file, 0o600)

    def _load_key(self) -> bytes:
        """Load encryption key from file."""
        with open(self.key_file, 'rb') as f:
            return f.read()

    def encrypt_value(self, value: str) -> str:
        """
        Encrypt a sensitive value.

        Args:
            value: Value to encrypt

        Returns:
            Base64 encoded encrypted value
        """
        if not value:
            return ""

        encrypted = self.cipher.encrypt(value.encode())
        return base64.b64encode(encrypted).decode()

    def decrypt_value(self, encrypted_value: str) -> str:
        """
        Decrypt a sensitive value.

        Args:
            encrypted_value: Base64 encoded encrypted value

        Returns:
            Decrypted original value
        """
        if not encrypted_value:
            return ""

        try:
            encrypted_bytes = base64.b64decode(encrypted_value.encode())
            decrypted = self.cipher.decrypt(encrypted_bytes)
            return decrypted.decode()
        except Exception as e:
            raise ValueError(f"Failed to decrypt value: {e}")

    def secure_config(self, config: Dict[str, Any], sensitive_fields: list) -> Dict[str, Any]:
        """
        Encrypt sensitive fields in a configuration dictionary.

        Args:
            config: Configuration dictionary
            sensitive_fields: List of field names to encrypt

        Returns:
            Configuration with encrypted sensitive fields
        """
        secured_config = config.copy()

        for field in sensitive_fields:
            if field in secured_config and secured_config[field]:
                secured_config[field] = self.encrypt_value(str(secured_config[field]))
                secured_config[f"{field}_encrypted"] = True

        return secured_config

    def unsecure_config(self, config: Dict[str, Any], sensitive_fields: list) -> Dict[str, Any]:
        """
        Decrypt sensitive fields in a configuration dictionary.

        Args:
            config: Configuration dictionary with encrypted fields
            sensitive_fields: List of field names to decrypt

        Returns:
            Configuration with decrypted sensitive fields
        """
        unsecured_config = config.copy()

        for field in sensitive_fields:
            if f"{field}_encrypted" in config and config[f"{field}_encrypted"]:
                if field in unsecured_config:
                    unsecured_config[field] = self.decrypt_value(unsecured_config[field])
                    # Remove encryption flag
                    unsecured_config.pop(f"{field}_encrypted", None)

        return unsecured_config

class InputValidator:
    """Validates and sanitizes user inputs."""

    @staticmethod
    def validate_account_name(name: str) -> bool:
        """
        Validate account name.

        Args:
            name: Account name to validate

        Returns:
            True if valid, False otherwise
        """
        if not name or len(name.strip()) < 3:
            return False

        # Allow only alphanumeric, spaces, hyphens, underscores
        import re
        pattern = r'^[a-zA-Z0-9\s_-]+$'
        return bool(re.match(pattern, name.strip()))

    @staticmethod
    def validate_api_key(api_key: str) -> bool:
        """
        Validate API key format.

        Args:
            api_key: API key to validate

        Returns:
            True if valid format, False otherwise
        """
        if not api_key or len(api_key.strip()) < 10:
            return False

        # Basic format validation (alphanumeric and common symbols)
        import re
        pattern = r'^[a-zA-Z0-9_.-]+$'
        return bool(re.match(pattern, api_key.strip()))

    @staticmethod
    def sanitize_input(user_input: str, max_length: int = 100) -> str:
        """
        Sanitize user input.

        Args:
            user_input: Raw user input
            max_length: Maximum allowed length

        Returns:
            Sanitized input
        """
        if not user_input:
            return ""

        # Strip whitespace and limit length
        sanitized = user_input.strip()[:max_length]

        # Remove potentially dangerous characters
        dangerous_chars = ['<', '>', '"', "'", '&', '\n', '\r', '\t']
        for char in dangerous_chars:
            sanitized = sanitized.replace(char, '')

        return sanitized

    @staticmethod
    def mask_sensitive_value(value: str, visible_chars: int = 4) -> str:
        """
        Mask sensitive value for logging/display.

        Args:
            value: Sensitive value to mask
            visible_chars: Number of characters to keep visible

        Returns:
            Masked value
        """
        if not value or len(value) <= visible_chars:
            return "*" * len(value) if value else ""

        return value[:visible_chars] + "*" * (len(value) - visible_chars)

# Convenience functions
def get_credential_manager() -> CredentialManager:
    """Get a singleton instance of CredentialManager."""
    if not hasattr(get_credential_manager, '_instance'):
        get_credential_manager._instance = CredentialManager()
    return get_credential_manager._instance

def encrypt_credentials(config: Dict[str, Any], sensitive_fields: list) -> Dict[str, Any]:
    """Convenience function to encrypt credentials in config."""
    manager = get_credential_manager()
    return manager.secure_config(config, sensitive_fields)

def decrypt_credentials(config: Dict[str, Any], sensitive_fields: list) -> Dict[str, Any]:
    """Convenience function to decrypt credentials in config."""
    manager = get_credential_manager()
    return manager.unsecure_config(config, sensitive_fields)