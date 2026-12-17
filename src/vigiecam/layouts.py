"""Dispositions de la mosaïque : arbres de séparateurs redimensionnables.

Une disposition est un arbre : les feuilles sont des emplacements de vignette, les
nœuds internes des séparateurs (`QSplitter`) que l'on peut faire glisser à la
souris. Rien n'est figé : chaque trait se déplace, et les proportions choisies sont
mémorisées par disposition (voir `Settings.mosaic_state`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union


@dataclass(frozen=True)
class Leaf:
    """Un emplacement de vignette."""


@dataclass(frozen=True)
class Split:
    """Des emplacements côte à côte (« h ») ou empilés (« v »)."""

    orientation: str
    children: tuple["Node", ...]
    weights: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        if self.orientation not in ("h", "v"):
            raise ValueError(f"orientation inconnue : {self.orientation!r}")
        if len(self.children) < 2:
            raise ValueError("un séparateur a besoin d'au moins deux enfants")
        if self.weights and len(self.weights) != len(self.children):
            raise ValueError("il faut une proportion par enfant")


Node = Union[Leaf, Split]


@dataclass(frozen=True)
class Arrangement:
    """Une disposition nommée, proposée dans le menu de la mosaïque."""

    key: str
    label: str
    short: str
    tree: Node
    family: str = "libre"

    @property
    def leaves(self) -> int:
        return count_leaves(self.tree)

    @property
    def cameras(self) -> str:
        return "1 caméra" if self.leaves == 1 else f"{self.leaves} caméras"


# ----- outils ---------------------------------------------------------------
def count_leaves(node: Node) -> int:
    if isinstance(node, Leaf):
        return 1
    return sum(count_leaves(child) for child in node.children)


def count_splitters(node: Node) -> int:
    if isinstance(node, Leaf):
        return 0
    return 1 + sum(count_splitters(child) for child in node.children)


def row(count: int) -> Node:
    """Des emplacements côte à côte, de même largeur."""
    if count <= 1:
        return Leaf()
    return Split("h", tuple(Leaf() for _ in range(count)), tuple(1.0 for _ in range(count)))


def column(count: int) -> Node:
    """Des emplacements empilés, de même hauteur."""
    if count <= 1:
        return Leaf()
    return Split("v", tuple(Leaf() for _ in range(count)), tuple(1.0 for _ in range(count)))


def grid(rows: int, cols: int) -> Node:
    """Grille régulière, chaque rangée étant une ligne de séparateurs."""
    rows = max(1, rows)
    cols = max(1, cols)
    if rows == 1 and cols == 1:
        return Leaf()
    if rows == 1:
        return row(cols)
    if cols == 1:
        return column(rows)
    return Split("v", tuple(row(cols) for _ in range(rows)), tuple(1.0 for _ in range(rows)))


SOLO_KEY = "grid-1x1"
DEFAULT_KEY = "grid-2x2"

ARRANGEMENTS: tuple[Arrangement, ...] = (
    Arrangement("grid-1x1", "1 × 1", "1 × 1", grid(1, 1), family="grille"),
    Arrangement("grid-2x2", "2 × 2", "2 × 2", grid(2, 2), family="grille"),
    Arrangement("grid-3x2", "3 × 2", "3 × 2", grid(2, 3), family="grille"),
    Arrangement("grid-3x3", "3 × 3", "3 × 3", grid(3, 3), family="grille"),
    Arrangement("grid-4x4", "4 × 4", "4 × 4", grid(4, 4), family="grille"),
    Arrangement(
        "big-left-2",
        "1 grande à gauche, 2 petites à droite",
        "1 + 2",
        Split("h", (Leaf(), column(2)), (0.66, 0.34)),
    ),
    Arrangement(
        "big-left-3",
        "1 grande à gauche, 3 petites à droite",
        "1 + 3",
        Split("h", (Leaf(), column(3)), (0.64, 0.36)),
    ),
    Arrangement(
        "big-left-4",
        "1 grande à gauche, 4 petites à droite",
        "1 + 4",
        Split("h", (Leaf(), Split("v", (row(2), row(2)), (0.5, 0.5))), (0.6, 0.4)),
    ),
    Arrangement(
        "big-right-2",
        "2 petites à gauche, 1 grande à droite",
        "2 + 1",
        Split("h", (column(2), Leaf()), (0.34, 0.66)),
    ),
    Arrangement(
        "big-top-2",
        "1 grande en haut, 2 petites en bas",
        "1 / 2",
        Split("v", (Leaf(), row(2)), (0.64, 0.36)),
    ),
    Arrangement(
        "big-top-3",
        "1 grande en haut, 3 petites en bas",
        "1 / 3",
        Split("v", (Leaf(), row(3)), (0.62, 0.38)),
    ),
)

_BY_KEY: dict[str, Arrangement] = {item.key: item for item in ARRANGEMENTS}

# Libellés de l'ancienne version (grilles stockées telles quelles dans la config).
ALIASES: dict[str, str] = {
    "1 × 1": "grid-1x1",
    "2 × 2": "grid-2x2",
    "3 × 2": "grid-3x2",
    "3 × 3": "grid-3x3",
    "4 × 4": "grid-4x4",
}

GRID_KEYS: tuple[str, ...] = tuple(item.key for item in ARRANGEMENTS if item.family == "grille")
FOCUS_KEYS: tuple[str, ...] = tuple(item.key for item in ARRANGEMENTS if item.family == "libre")


def get(key: str | None) -> Arrangement:
    """Disposition demandée, ou la mosaïque 2 × 2 si la clé est inconnue."""
    text = str(key or "").strip()
    if text in _BY_KEY:
        return _BY_KEY[text]
    if text in ALIASES:
        return _BY_KEY[ALIASES[text]]
    return _BY_KEY[DEFAULT_KEY]


def keys() -> tuple[str, ...]:
    return tuple(item.key for item in ARRANGEMENTS)
