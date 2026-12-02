"""Permite que pytest importe main.py de entrega_4, los módulos de entrega_3 y el paquete `clinica` de entrega_2 desde la raíz del repo."""

import sys
from pathlib import Path

ENTREGA_4 = Path(__file__).resolve().parent.parent
RAIZ = ENTREGA_4.parent
# Se reusan las entregas anteriores sin moverlas ni modificarlas (design D1).
for carpeta in (RAIZ / "entrega_2", RAIZ / "entrega_3", ENTREGA_4):
    sys.path.insert(0, str(carpeta))
