# -*- coding: utf-8 -*-
"""
Script de build para a Vercel:
Copia static/* (incluindo subpastas como vendor/pdfjs/) -> public/
e Materiais/*.pdf -> public/materiais/ para entrega via CDN estática da Vercel.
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
        elif item.is_dir():
            shutil.copytree(item, PUBLIC_DIR / item.name, dirs_exist_ok=True)

    if MATERIAIS_DIR.exists():
        for pdf in MATERIAIS_DIR.iterdir():
            if pdf.is_file():
                shutil.copy2(pdf, PUBLIC_MATERIAIS / pdf.name)

    print(
        f"[build_vercel] public/ pronto: "
        f"{len(list(PUBLIC_DIR.glob('*')))} entradas na raiz, "
        f"{len(list(PUBLIC_MATERIAIS.glob('*.pdf')))} PDFs em public/materiais/"
    )


if __name__ == "__main__":
    main()
