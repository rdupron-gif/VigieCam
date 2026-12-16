"""Point d'entrée de l'exécutable empaqueté."""

from __future__ import annotations

import sys

from vigiecam.app import main

if __name__ == "__main__":
    sys.exit(main())
