"""Parlaklık tuşları: python3 isik.py +10"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sistem

p = sistem.parlaklik_oku()
if p is not None:
    sistem.parlaklik(p + int(sys.argv[1]))
