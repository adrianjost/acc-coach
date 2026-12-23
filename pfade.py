"""Speicherort der Daten und Aufruf der einzelnen Programmteile (als Skript wie als exe)."""
import os, sys
VERSION = '0.1.0'
DATEN = os.environ.get('ACC_COACH_DATA') or os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'ACC-Coach')
RUN = os.path.join(DATEN, 'runden'); os.makedirs(RUN, exist_ok=True)
def aufruf(teil, *args):
    basis = [sys.executable] if getattr(sys, 'frozen', False) else [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'start.py')]
    return basis+['--part', teil, *args]
