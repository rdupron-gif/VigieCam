"""Chiffrement des mots de passe avec DPAPI (API Windows CryptProtectData).

Les mots de passe sont chiffrés avec la clé de l'utilisateur Windows courant :
le fichier de configuration reste illisible pour un autre compte ou sur une
autre machine, sans mot de passe maître à saisir.
"""

from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import wintypes

PREFIX_DPAPI = "dpapi:"
PREFIX_PLAIN = "plain:"

_DPAPI_AVAILABLE = sys.platform == "win32"

if _DPAPI_AVAILABLE:  # pragma: no branch - spécifique Windows

    class _DataBlob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    _crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DataBlob),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    _crypt32.CryptProtectData.restype = wintypes.BOOL
    _crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DataBlob),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    _crypt32.CryptUnprotectData.restype = wintypes.BOOL
    _kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    _kernel32.LocalFree.restype = ctypes.c_void_p

    _CRYPTPROTECT_UI_FORBIDDEN = 0x1
    _ENTROPY = b"VigieCam/configuration/1"


def _blob(data: bytes) -> tuple["_DataBlob", ctypes.Array]:
    buffer = ctypes.create_string_buffer(data, len(data))
    return _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), buffer


def _take(blob: "_DataBlob") -> bytes:
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        _kernel32.LocalFree(ctypes.cast(blob.pbData, ctypes.c_void_p))


def protect(text: str) -> str:
    """Retourne une chaîne stockable (préfixée) représentant ``text`` chiffré."""
    if not text:
        return ""
    if not _DPAPI_AVAILABLE:
        return PREFIX_PLAIN + base64.b64encode(text.encode("utf-8")).decode("ascii")

    data_in, _keep_in = _blob(text.encode("utf-8"))
    entropy, _keep_entropy = _blob(_ENTROPY)
    data_out = _DataBlob()
    ok = _crypt32.CryptProtectData(
        ctypes.byref(data_in), "VigieCam", ctypes.byref(entropy), None, None,
        _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(data_out),
    )
    if not ok:
        return PREFIX_PLAIN + base64.b64encode(text.encode("utf-8")).decode("ascii")
    try:
        return PREFIX_DPAPI + base64.b64encode(_take(data_out)).decode("ascii")
    finally:
        pass


def unprotect(token: str) -> str:
    """Déchiffre une valeur produite par :func:`protect` (tolérant aux anciennes valeurs)."""
    if not token:
        return ""
    if token.startswith(PREFIX_PLAIN):
        try:
            return base64.b64decode(token[len(PREFIX_PLAIN):]).decode("utf-8")
        except Exception:
            return ""
    if not token.startswith(PREFIX_DPAPI):
        # Valeur héritée en clair.
        return token
    if not _DPAPI_AVAILABLE:
        return ""

    try:
        raw = base64.b64decode(token[len(PREFIX_DPAPI):])
    except Exception:
        return ""

    data_in, _keep_in = _blob(raw)
    entropy, _keep_entropy = _blob(_ENTROPY)
    data_out = _DataBlob()
    description = wintypes.LPWSTR()
    ok = _crypt32.CryptUnprotectData(
        ctypes.byref(data_in), ctypes.byref(description), ctypes.byref(entropy), None, None,
        _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(data_out),
    )
    if description:
        _kernel32.LocalFree(ctypes.cast(description, ctypes.c_void_p))
    if not ok:
        return ""
    try:
        return _take(data_out).decode("utf-8", "replace")
    except Exception:
        return ""
