# -*- coding: utf-8 -*-
"""
Script de build para a Vercel:
Copia static/* -> public/ e Materiais/*.pdf -> public/materiais/
para que a interface e todos os PDFs (inclusive os > 25 MB) sejam servidos
diretamente pela CDN estática da Vercel com suporte a #page=N, sem duplicar arquivos no Git.
"""
from pathlib import Path
import shutil

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MATERIAIS_DIR = BASE_DIR / "Materiais"
PUBLIC_DIR = BASE_DIR / "public"
PUBLIC_MATERIAIS = PUBLIC_DIR / "materiais"


def main() -> None:
    if PUBLIC_DIR.exists():
        shutil.rmtree(PUBLIC_DIR)
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_MATERIAIS.mkdir(parents=True, exist_ok=True)

    for item in STATIC_DIR.iterdir():
        if item.is_file():
            shutil.copy2(item, PUBLIC_DIR / item.name)

    if MATERIAIS_DIR.exists():
        for pdf in MATERIAIS_DIR.iterdir():
            if pdf.is_file():
                shutil.copy2(pdf, PUBLIC_MATERIAIS / pdf.name)

    print(
        f"[build_vercel] public/ pronto: "
        f"{len(list(PUBLIC_DIR.glob('*')))} itens na raiz, "
        f"{len(list(PUBLIC_MATERIAIS.glob('*.pdf')))} PDFs em public/materiais/"
    )


if __name__ == "__main__":
    main()
