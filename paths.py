"""Where the data is stored, and how to launch each part of the program (as a script or as the exe)."""
import os, sys
VERSION = '0.1.2'
DATA = os.environ.get('ACC_COACH_DATA') or os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'ACC-Coach')
LAP_DIR = os.path.join(DATA, 'laps'); os.makedirs(LAP_DIR, exist_ok=True)
def command(part, *args):
    base = [sys.executable] if getattr(sys, 'frozen', False) else [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'start.py')]
    return base+['--part', part, *args]
