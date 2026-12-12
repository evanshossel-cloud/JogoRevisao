# -*- coding: utf-8 -*-
"""
Entrypoint Serverless Python para a Vercel (/api/*).
Toda a lógica é compartilhada com server.py e engine.py (persistindo no Vercel Blob privado).
"""
from http.server import BaseHTTPRequestHandler
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from server import SniperRequestHandler  # noqa: E402


class handler(SniperRequestHandler, BaseHTTPRequestHandler):
    """Classe handler detectada automaticamente pelo runtime Python da Vercel."""
    pass
