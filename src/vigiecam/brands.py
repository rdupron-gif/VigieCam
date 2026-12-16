"""Catalogue des marques de caméras et de leurs gabarits d'URL RTSP.

Chaque gabarit ne décrit que la *partie chemin* de l'URL ; l'hôte, le port et
les identifiants sont assemblés par :mod:`vigiecam.rtsp`. Les modèles RTSP
réutilisés par plusieurs constructeurs (OEM) sont regroupés pour éviter les
doublons : Annke, Swann, LTS, etc. parlent « hikvision » ; Amcrest, Lorex,
Imou parlent « dahua ».
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BrandPreset:
    """Un constructeur (ou une famille) avec ses chemins de flux principal/secondaire."""

    key: str
    label: str
    main_path: str
    sub_path: str | None = None
    default_port: int = 554
    supports_channel: bool = False
    note: str = ""

    @property
    def is_custom(self) -> bool:
        return self.key == CUSTOM_KEY


CUSTOM_KEY = "custom"

BRANDS: tuple[BrandPreset, ...] = (
    BrandPreset(
        key="hikvision",
        label="Hikvision (IP, NVR, DVR)",
        main_path="/Streaming/Channels/{channel}01",
        sub_path="/Streaming/Channels/{channel}02",
        supports_channel=True,
        note="Canal 1 = caméra 1 sur un NVR. Le sous-flux (02) est plus léger pour les mosaïques.",
    ),
    BrandPreset(
        key="dahua",
        label="Dahua (IP, NVR, XVR)",
        main_path="/cam/realmonitor?channel={channel}&subtype=0",
        sub_path="/cam/realmonitor?channel={channel}&subtype=1",
        supports_channel=True,
        note="Sur un NVR, « canal » correspond au numéro de la caméra.",
    ),
    BrandPreset(
        key="amcrest",
        label="Amcrest (OEM Dahua)",
        main_path="/cam/realmonitor?channel={channel}&subtype=0",
        sub_path="/cam/realmonitor?channel={channel}&subtype=1",
        supports_channel=True,
    ),
    BrandPreset(
        key="lorex",
        label="Lorex (OEM Dahua)",
        main_path="/cam/realmonitor?channel={channel}&subtype=0",
        sub_path="/cam/realmonitor?channel={channel}&subtype=1",
        supports_channel=True,
    ),
    BrandPreset(
        key="imou",
        label="Imou (OEM Dahua)",
        main_path="/cam/realmonitor?channel={channel}&subtype=0",
        sub_path="/cam/realmonitor?channel={channel}&subtype=1",
        supports_channel=True,
        note="Les modèles récents exigent un mot de passe « mot de passe de l'appareil » défini dans l'app Imou.",
    ),
    BrandPreset(
        key="annke",
        label="Annke (OEM Hikvision)",
        main_path="/Streaming/Channels/{channel}01",
        sub_path="/Streaming/Channels/{channel}02",
        supports_channel=True,
    ),
    BrandPreset(
        key="swann",
        label="Swann (OEM Hikvision)",
        main_path="/Streaming/Channels/{channel}01",
        sub_path="/Streaming/Channels/{channel}02",
        supports_channel=True,
        note="Certains modèles anciens utilisent /ch01/0 : voir « URL personnalisée ».",
    ),
    BrandPreset(
        key="tapo",
        label="TP-Link Tapo",
        main_path="/stream1",
        sub_path="/stream2",
        note="Active le RTSP dans l'app Tapo puis crée un compte « caméra » (utilisateur + mot de passe).",
    ),
    BrandPreset(
        key="vigi",
        label="TP-Link VIGI",
        main_path="/stream1",
        sub_path="/stream2",
    ),
    BrandPreset(
        key="reolink",
        label="Reolink",
        main_path="/h264Preview_{channel:02d}_main",
        sub_path="/h264Preview_{channel:02d}_sub",
        supports_channel=True,
        note="Anciens firmwares : /Preview_{channel:02d}_main. En HTTPS/8443, choisir le port 443.",
    ),
    BrandPreset(
        key="uniview",
        label="Uniview / UNV",
        main_path="/media/video1",
        sub_path="/media/video2",
    ),
    BrandPreset(
        key="axis",
        label="Axis",
        main_path="/axis-media/media.amp",
        sub_path="/axis-media/media.amp?videocodec=h264&resolution=640x480",
    ),
    BrandPreset(
        key="hanwha",
        label="Hanwha / Wisenet / Samsung",
        main_path="/profile2/media.smp",
        sub_path="/profile3/media.smp",
    ),
    BrandPreset(
        key="vivotek",
        label="Vivotek",
        main_path="/live.sdp",
        sub_path="/live2.sdp",
    ),
    BrandPreset(
        key="foscam",
        label="Foscam",
        main_path="/videoMain",
        sub_path="/videoSub",
    ),
    BrandPreset(
        key="instar",
        label="INSTAR",
        main_path="/12",
        sub_path="/11",
    ),
    BrandPreset(
        key="panasonic",
        label="Panasonic",
        main_path="/MediaInput/h264/stream_1",
        sub_path="/MediaInput/h264/stream_2",
    ),
    BrandPreset(
        key="bosch",
        label="Bosch",
        main_path="/rtsp_tunnel?h26x=4&line=1&inst=1",
    ),
    BrandPreset(
        key="geovision",
        label="GeoVision",
        main_path="/CH{channel:03d}.sdp",
        default_port=8554,
        supports_channel=True,
    ),
    BrandPreset(
        key="ezviz",
        label="EZVIZ (code de vérification)",
        main_path="/Streaming/Channels/{channel}01",
        sub_path="/Streaming/Channels/{channel}02",
        supports_channel=True,
        note="Le mot de passe est le code de vérification à 6 lettres affiché sous la caméra (menu RTSP de l'app EZVIZ).",
    ),
    BrandPreset(
        key=CUSTOM_KEY,
        label="Autre / URL personnalisée",
        main_path="",
        note="Colle l'URL complète du flux (les variables {user} {password} {host} {port} {channel} restent utilisables).",
    ),
)

_BY_KEY = {brand.key: brand for brand in BRANDS}


def get(key: str) -> BrandPreset:
    """Retourne le preset demandé, ou le preset « personnalisé » à défaut."""
    return _BY_KEY.get(key, _BY_KEY[CUSTOM_KEY])


def labels() -> list[tuple[str, str]]:
    """Liste (clé, libellé) pour les listes déroulantes, triée par libellé."""
    return sorted(((b.key, b.label) for b in BRANDS), key=lambda item: item[1].lower())


def path_for(brand: BrandPreset, stream: str, channel: int) -> str:
    """Chemin RTSP du flux demandé (« main » ou « sub ») pour une marque et un canal."""
    template = brand.sub_path if stream == "sub" and brand.sub_path else brand.main_path
    if not template:
        return ""
    try:
        return template.format(channel=int(channel or 1))
    except (KeyError, ValueError):
        return template
