from __future__ import annotations


class IdentityError(ValueError):
    pass


class UnsupportedSigningAlgorithmError(IdentityError):
    pass


class RegistryKeyNotFoundError(IdentityError):
    pass


class SignatureVerificationError(IdentityError):
    pass


class MalformedSignatureError(IdentityError):
    pass


class MissingSignatureError(IdentityError):
    pass


class AgentKeyOwnershipMismatchError(IdentityError):
    pass


class LegacyUnsignedExternalNotAllowedError(IdentityError):
    pass
