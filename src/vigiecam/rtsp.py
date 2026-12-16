"""Assemblage et validation des URL RTSP."""

from __future__ import annotations

import re
from urllib.parse import quote, urlsplit

from . import brands

# Seuls ces caractères cassent réellement la structure d'une URL :
# ils sont encodés dans les identifiants, le reste est laissé tel quel pour
# rester compatible avec le plus grand nombre de firmwares.
_RESERVED = {
    "@": "%40",
    ":": "%3A",
    "/": "%2F",
    "?": "%3F",
    "#": "%23",
    "%": "%25",
    " ": "%20",
    "\\": "%5C",
}

_DEFAULT_PORTS = {"rtsp": "554", "rtsps": "322", "http": "80", "https": "443"}


def encode_userinfo(value: str) -> str:
    """Échappe les caractères réservés d'un nom d'utilisateur ou d'un mot de passe."""
    return "".join(_RESERVED.get(char, char) for char in value or "")


def mask_credentials(url: str) -> str:
    """Remplace le mot de passe par « •••• » pour l'affichage et les journaux."""
    if "://" not in url:
        return url
    scheme, rest = url.split("://", 1)
    if "@" not in rest:
        return url
    userinfo, hostpart = rest.rsplit("@", 1)
    if ":" in userinfo:
        user, _sep, _password = userinfo.partition(":")
        userinfo = f"{user}:••••"
    return f"{scheme}://{userinfo}@{hostpart}"


def _split_host_port(camera) -> tuple[str, int]:
    host = (camera.host or "").strip()
    # Tolère un hôte saisi sous la forme « 192.168.1.10:554 » ou « rtsp://… ».
    if "://" in host:
        host = host.split("://", 1)[1]
    host = host.split("/", 1)[0]
    port = int(camera.port or brands.get(camera.brand).default_port or 554)
    if ":" in host and not host.startswith("["):
        candidate_host, _sep, candidate_port = host.rpartition(":")
        if candidate_port.isdigit():
            host, port = candidate_host, int(candidate_port)
    return host.strip("[]"), port


def build_url(camera) -> str:
    """URL RTSP complète de la caméra selon sa marque, son flux et son canal."""
    brand = brands.get(camera.brand)
    host, port = _split_host_port(camera)

    if brand.is_custom:
        return _expand_custom(camera, host, port)

    path = brands.path_for(brand, camera.stream, camera.channel)
    if not path.startswith("/"):
        path = "/" + path

    credentials = ""
    if camera.username:
        credentials = encode_userinfo(camera.username)
        if camera.password:
            credentials += ":" + encode_userinfo(camera.password)
        credentials += "@"

    target = host or "192.168.1.10"
    return f"rtsp://{credentials}{target}:{port}{path}"


def _expand_custom(camera, host: str, port: int) -> str:
    template = (camera.custom_url or "").strip()
    if not template:
        return ""
    values = {
        "user": quote(camera.username or "", safe=""),
        "username": quote(camera.username or "", safe=""),
        "password": quote(camera.password or "", safe=""),
        "host": host,
        "port": port,
        "channel": int(camera.channel or 1),
    }
    raw_values = {
        **values,
        "user": camera.username or "",
        "username": camera.username or "",
        "password": camera.password or "",
    }
    try:
        return template.format(**values)
    except (KeyError, ValueError, IndexError):
        try:
            return template.format(**raw_values)
        except Exception:
            return template


def validate(camera) -> list[str]:
    """Retourne la liste des problèmes empêchant la lecture du flux."""
    problems: list[str] = []
    if not (camera.name or "").strip():
        problems.append("Donne un nom à la caméra.")

    url = build_url(camera)
    if not url:
        problems.append("Renseigne l'URL du flux RTSP.")
        return problems

    parts = urlsplit(url)
    if parts.scheme.lower() not in {"rtsp", "rtsps", "http", "https"}:
        problems.append("L'URL doit commencer par rtsp:// (ou rtsps://).")
    if not parts.hostname:
        problems.append("L'adresse IP ou le nom d'hôte est invalide.")
    if not (1 <= int(camera.port or 0) <= 65535):
        problems.append("Le port doit être compris entre 1 et 65535.")
    if not parts.path:
        problems.append("Le chemin du flux est vide.")
    return problems


_IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def looks_like_ip_host(host: str) -> bool:
    return bool(_IPV4.match((host or "").strip()))
