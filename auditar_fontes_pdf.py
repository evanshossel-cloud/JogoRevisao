# -*- coding: utf-8 -*-
"""
Auditor e Compilador Determinístico de Fontes PDF (Padrão Comercial 100% Confiável)
===================================================================================
Garante que 100% das questões em `data/cards_*.json` possuam:
  1. `source_pdf` existente em `Materiais/` e `source_page` dentro do intervalo
     estritamente didático/legal (nunca Capa, Sumário, Lista de Questões,
     Questões Comentadas, Simulado, Gabarito ou Resumo Mestre).
  2. Isolamento de capítulo em apostilas estruturadas por capítulos.
  3. Dupla âncora literal verificável na mesma página (`source_anchor` no início
     da regra/artigo e `source_evidence` na linha/trecho exato que comprova a resposta).
  4. `source_rect` ([x0, y0, x1, y1] normalizado 0..1) calculado geometricamente via
     PyMuPDF (`rawdict`) cobrindo do início de `source_anchor` até o fim de
     `source_evidence`, sem jamais cortar o inciso/fórmula da resposta.
  5. `source_snippet` limpo (com reconstrução de espaços por kerning) e livre de
     cabeçalhos de questões de prova (`QUESTÃO autoral`, `(INÉDITA/2026)`, `(CESPE`, etc.).
  6. Consistência entre `source_ref` e `source_pdf` / `source_page`.

Uso:
  - Apenas auditar (CI / pré-deploy, falha com exit code 1 se houver qualquer desvio):
      python auditar_fontes_pdf.py
  - Aplicar mapeamentos verificados e recalcular `source_rect` + `source_snippet`:
      python auditar_fontes_pdf.py --recompute
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pymupdf

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MATERIAIS_DIR = BASE_DIR / "Materiais"

DECK_FILES = [
    ("ricd", DATA_DIR / "cards_ricd.json"),
    ("fala_ia", DATA_DIR / "cards_fala_ia.json"),
    ("licitacoes", DATA_DIR / "cards_licitacoes.json"),
]

# Limites estritos de páginas de TEORIA DIDÁTICA / TEXTO LEGAL por PDF
VALID_THEORY_PAGE_RANGES: Dict[str, Tuple[int, int]] = {
    "01- RICD_Aula 01 (21-09-2025).pdf": (3, 57),
    "02- RICD_Aula 02 (08-10-2025).pdf": (3, 66),
    "03- RICD_Aula 03 (21-09-2025).pdf": (4, 30),
    "04- RICD_Aula 04 (20-11-2025).pdf": (4, 86),
    "05- Das comissões RICD_Aula 05 (21-09-2025).pdf": (4, 67),
    "06- Das Comissões parte II RICD_Aula 06 (21-09-2025) (1).pdf": (4, 64),
    "07- Das proposições RICD_Aula 07 (26-11-2025).pdf": (4, 66),
    "8- Da apreciação das proposições PARTE I RICD_Aula 08 (21-09-2025).pdf": (4, 63),
    "12- Dos Deputados TITULO VII RICD_Aula 11 (21-12-2025).pdf": (4, 57),
    "2.2 ATUALIZAÇÃO RICD - TecLeg - Aula 02_ATUALIZAÇÃO 08-10-25.pdf": (1, 3),
    "4.1- RICD - TecLeg - Aula 04_ADENDOS E ATUALIZAÇÕES.pdf": (1, 8),
    "7.1- Das proposições atualizado RICD - TecLeg - Aula 07_ATUALIZAÇÃO 26-11-25.pdf": (1, 1),
    "Apostila_Reconhecimento_de_Fala_Transcricao_e_IA_Edicao_Definitiva.pdf": (12, 166),
    "2026-11-27-15-26-46-ce5b651ddaef4b8bbf4b70b38bd31721.pdf": (3, 47),
    "LEI 14133_21 LICITAÇÃO E CONTRATOS - Google Docs.pdf": (1, 99),
}

APOSTILA_FILENAME = "Apostila_Reconhecimento_de_Fala_Transcricao_e_IA_Edicao_Definitiva.pdf"
GRAN_FILENAME = "2026-11-27-15-26-46-ce5b651ddaef4b8bbf4b70b38bd31721.pdf"

APOSTILA_CHAPTER_RANGES: Dict[str, Tuple[int, int]] = {
    "01": (12, 26),
    "02": (27, 40),
    "03": (41, 57),
    "04": (58, 63),
    "05": (64, 75),
    "06": (76, 89),
    "07": (90, 100),
    "08": (101, 113),
    "09": (114, 128),
    "10": (129, 144),
    "11": (145, 159),
    "12": (145, 166),
}

# Exceções didáticas legítimas (ex.: Estudo de Caso Real da Câmara dos Deputados no Cap. 12 pág. 160)
CHAPTER_CROSS_REF_ALLOWLIST = {
    "fala-c08-001": (160, 166),
    "fala-c08-002": (160, 166),
}

FORBIDDEN_SNIPPET_PATTERNS = [
    re.compile(r"QUEST[ÃA]O\s*·\s*Quest[ãa]o\s+autoral", re.IGNORECASE),
    re.compile(r"\b\d{3}\.\s*(?:\d{3}\.\s*)?\(IN[ÉE]DITA/\d{4}\)", re.IGNORECASE),
    re.compile(r"\((?:CESPE|CEBRASPE|FCC|FGV|CEFOR|IBADE)[\s,–-]", re.IGNORECASE),
    re.compile(r"\bGabarito:\s*(?:Certo|Errado|Letra|Anulado)", re.IGNORECASE),
    re.compile(r"Recupera[çc][ãa]o\s+ativa:", re.IGNORECASE),
]


def norm_alnum(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s or "")
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", ascii_str.lower())


class PdfPageIndexCache:
    def __init__(self) -> None:
        self._docs: Dict[str, pymupdf.Document] = {}
        self._pages: Dict[Tuple[str, int], Dict[str, Any]] = {}

    def get_doc(self, pdf_name: str) -> pymupdf.Document:
        if pdf_name not in self._docs:
            p = MATERIAIS_DIR / pdf_name
            if not p.is_file():
                raise FileNotFoundError(f"PDF não encontrado em Materiais/: {pdf_name}")
            self._docs[pdf_name] = pymupdf.open(str(p))
        return self._docs[pdf_name]

    def get_page_data(self, pdf_name: str, page_no: int) -> Dict[str, Any]:
        key = (pdf_name, page_no)
        if key in self._pages:
            return self._pages[key]

        doc = self.get_doc(pdf_name)
        page = doc[page_no - 1]
        pw = float(page.rect.width)
        ph = float(page.rect.height)

        rd = page.get_text("rawdict")
        lines = []
        for blk in rd.get("blocks", []):
            if "lines" not in blk:
                continue
            for ln in blk["lines"]:
                chars_spaced: List[str] = []
                prev_x1: Optional[float] = None
                lx0, ly0, lx1, ly1 = 99999.0, 99999.0, 0.0, 0.0
                for sp in ln.get("spans", []):
                    fsize = float(sp.get("size", 10.0) or 10.0)
                    for ch in sp.get("chars", []):
                        c = ch.get("c", "")
                        if c in "\u200b\u200c\u200d\ufeff\u00ad":
                            continue
                        bx0, by0, bx1, by1 = ch["bbox"]
                        if c.strip():
                            lx0 = min(lx0, bx0)
                            ly0 = min(ly0, by0)
                            lx1 = max(lx1, bx1)
                            ly1 = max(ly1, by1)
                        if (
                            prev_x1 is not None
                            and (bx0 - prev_x1) > fsize * 0.12
                            and (not chars_spaced or chars_spaced[-1] != " ")
                        ):
                            chars_spaced.append(" ")
                        chars_spaced.append(c)
                        prev_x1 = bx1
                text = re.sub(r"\s+", " ", "".join(chars_spaced)).strip()
                if not text or lx1 <= lx0:
                    continue
                lines.append(
                    {
                        "text": text,
                        "norm": norm_alnum(text),
                        "bbox": (lx0, ly0, lx1, ly1),
                    }
                )

        full_norm_parts: List[str] = []
        char_to_line: List[int] = []
        for l_idx, ln in enumerate(lines):
            n = ln["norm"]
            if not n:
                continue
            full_norm_parts.append(n)
            char_to_line.extend([l_idx] * len(n))

        pdata = {
            "page_no": page_no,
            "width": pw,
            "height": ph,
            "lines": lines,
            "full_norm": "".join(full_norm_parts),
            "char_to_line": char_to_line,
        }
        self._pages[key] = pdata
        return pdata


def compute_exact_rect_and_snippet(
    pdata: Dict[str, Any],
    source_anchor: str,
    source_evidence: str,
) -> Tuple[Optional[List[float]], str, Optional[str]]:
    a_norm = norm_alnum(source_anchor)
    e_norm = norm_alnum(source_evidence)
    if len(a_norm) < 12:
        return None, "", f"source_anchor muito curto ({len(a_norm)} chars alnum)"
    if len(e_norm) < 8:
        return None, "", f"source_evidence muito curto ({len(e_norm)} chars alnum)"

    full = pdata["full_norm"]
    pos_a = full.find(a_norm)
    if pos_a == -1:
        return None, "", f"source_anchor não encontrado na pág. {pdata['page_no']}: {source_anchor!r}"

    pos_e = full.find(e_norm, pos_a)
    if pos_e == -1:
        return None, "", f"source_evidence não encontrado após source_anchor na pág. {pdata['page_no']}: {source_evidence!r}"

    end_e = pos_e + len(e_norm) - 1
    l_start = pdata["char_to_line"][pos_a]
    l_end = pdata["char_to_line"][end_e]

    span_lines = l_end - l_start + 1
    if span_lines > 28:
        return None, "", f"Intervalo entre âncora e evidência muito extenso ({span_lines} linhas > 28)"

    rect_lines = pdata["lines"][l_start : l_end + 1]
    x0 = min(l["bbox"][0] for l in rect_lines) / pdata["width"]
    y0 = min(l["bbox"][1] for l in rect_lines) / pdata["height"]
    x1 = max(l["bbox"][2] for l in rect_lines) / pdata["width"]
    y1 = max(l["bbox"][3] for l in rect_lines) / pdata["height"]

    pad_x, pad_y = 0.010, 0.006
    norm_rect = [
        round(max(0.0, x0 - pad_x), 4),
        round(max(0.0, y0 - pad_y), 4),
        round(min(1.0, x1 + pad_x), 4),
        round(min(1.0, y1 + pad_y), 4),
    ]

    raw_text = " ".join(l["text"] for l in rect_lines)
    snippet = (raw_text[:220].rstrip() + "...") if len(raw_text) > 223 else raw_text
    return norm_rect, snippet, None


def audit_all_decks(recompute: bool = False) -> int:
    cache = PdfPageIndexCache()
    errors: List[str] = []
    seen_ids = set()
    total_cards = 0

    for expected_subj, deck_path in DECK_FILES:
        if not deck_path.is_file():
            errors.append(f"[FATAL] Arquivo ausente: {deck_path}")
            continue
        cards = json.loads(deck_path.read_text(encoding="utf-8"))
        modified = False

        for c in cards:
            total_cards += 1
            cid = str(c.get("id", "")).strip()
            if not cid:
                errors.append(f"[{deck_path.name}] Cartão sem ID")
                continue
            if cid in seen_ids:
                errors.append(f"[{cid}] ID duplicado")
            seen_ids.add(cid)

            if c.get("subject") != expected_subj:
                errors.append(f"[{cid}] subject={c.get('subject')!r} != {expected_subj!r}")

            prompt = str(c.get("prompt", ""))
            answer = str(c.get("answer", ""))
            opts = c.get("options") or []
            if prompt.count("{{lacuna}}") != 1:
                errors.append(f"[{cid}] prompt deve conter exatamente 1 {{{{lacuna}}}}")
            if len(opts) != 4 or len(set(opts)) != 4 or answer not in opts:
                errors.append(f"[{cid}] opções inválidas ou resposta ausente das opções")

            pdf_name = str(c.get("source_pdf", "")).strip()
            page_no = int(c.get("source_page", 0) or 0)
            try:
                doc = cache.get_doc(pdf_name)
            except Exception as exc:
                errors.append(f"[{cid}] {exc}")
                continue

            if not (1 <= page_no <= len(doc)):
                errors.append(f"[{cid}] source_page={page_no} fora de 1..{len(doc)} em {pdf_name}")
                continue

            # 1) Limite de seção teórica/legal
            if pdf_name in VALID_THEORY_PAGE_RANGES:
                lo, hi = VALID_THEORY_PAGE_RANGES[pdf_name]
                if not (lo <= page_no <= hi):
                    errors.append(
                        f"[{cid}] pág. {page_no} fora da seção teórica ({lo}..{hi}) em {pdf_name}"
                    )

            # 2) Isolamento de capítulo na Apostila Definitiva de Fala & IA
            if pdf_name == APOSTILA_FILENAME and cid.startswith("fala-c"):
                m = re.match(r"fala-c(\d+)-", cid)
                if m:
                    ch = m.group(1)
                    clo, chi = CHAPTER_CROSS_REF_ALLOWLIST.get(
                        cid, APOSTILA_CHAPTER_RANGES.get(ch, (12, 166))
                    )
                    if not (clo <= page_no <= chi):
                        errors.append(
                            f"[{cid}] pág. {page_no} fora do Capítulo {ch} ({clo}..{chi}) na Apostila"
                        )

            # 3) Consistência de citação source_ref vs source_pdf
            sref = str(c.get("source_ref", "")).strip()
            if pdf_name == GRAN_FILENAME and "apostila definitiva" in sref.lower():
                errors.append(f"[{cid}] source_ref cita 'Apostila Definitiva' mas aponta para {pdf_name}")
            if pdf_name == APOSTILA_FILENAME and "material complementar" in sref.lower():
                errors.append(f"[{cid}] source_ref cita 'Material Complementar' mas aponta para {pdf_name}")

            # 4) Verificação literal de dupla âncora e cálculo geométrico de source_rect
            anchor = str(c.get("source_anchor", "")).strip()
            evidence = str(c.get("source_evidence", "")).strip()
            pdata = cache.get_page_data(pdf_name, page_no)

            if not anchor or not evidence:
                errors.append(f"[{cid}] source_anchor ou source_evidence ausente")
                continue

            rect, snippet, err = compute_exact_rect_and_snippet(pdata, anchor, evidence)
            if err or not rect:
                errors.append(f"[{cid}] {err}")
                continue

            if recompute:
                if c.get("source_rect") != rect or c.get("source_snippet") != snippet:
                    c["source_rect"] = rect
                    c["source_snippet"] = snippet
                    modified = True

            cur_rect = c.get("source_rect")
            if (
                not isinstance(cur_rect, list)
                or len(cur_rect) != 4
                or not (0.0 <= cur_rect[0] < cur_rect[2] <= 1.0)
                or not (0.0 <= cur_rect[1] < cur_rect[3] <= 1.0)
                or (cur_rect[3] - cur_rect[1]) < 0.010
                or (cur_rect[3] - cur_rect[1]) > 0.85
            ):
                errors.append(f"[{cid}] source_rect inválido: {cur_rect}")
                continue

            # 5) Guarda contra blocos de questões de prova / simulado dentro do trecho destacado
            page_obj = doc[page_no - 1]
            clip_box = pymupdf.Rect(
                cur_rect[0] * page_obj.rect.width,
                cur_rect[1] * page_obj.rect.height,
                cur_rect[2] * page_obj.rect.width,
                cur_rect[3] * page_obj.rect.height,
            )
            clipped_txt = " ".join(page_obj.get_text("text", clip=clip_box).split())
            check_surface = f"{clipped_txt} {c.get('source_snippet', '')}"
            for fpat in FORBIDDEN_SNIPPET_PATTERNS:
                if fpat.search(check_surface):
                    errors.append(
                        f"[{cid}] trecho destacado contém bloco de exercício/prova proibido ({fpat.pattern}) na pág. {page_no}"
                    )
                    break

            # 6) Confirma que o texto dentro de source_rect realmente contém anchor e evidence
            clipped_norm = norm_alnum(clipped_txt)
            if norm_alnum(anchor) not in clipped_norm or norm_alnum(evidence) not in clipped_norm:
                errors.append(
                    f"[{cid}] texto extraído fisicamente de source_rect na pág. {page_no} não contém anchor/evidence completos"
                )

        if recompute and modified:
            deck_path.write_text(
                json.dumps(cards, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(f"[ ATUALIZADO ] {deck_path.name} ({len(cards)} cartões)")

    if errors:
        print(f"\nFALHA NA AUDITORIA DE FONTES PDF: {len(errors)} erro(s) encontrado(s) em {total_cards} cartões:")
        for e in errors[:60]:
            print(f"  ✗ {e}")
        if len(errors) > 60:
            print(f"  ... e mais {len(errors) - 60} erro(s).")
        return 1

    print(
        f"✓ AUDITORIA COMERCIAL 100% APROVADA: {total_cards}/{total_cards} questões verificadas "
        f"(página teórica exata + dupla âncora literal + caixa geométrica validada nos 15 PDFs)!"
    )
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--recompute",
        action="store_true",
        help="Recalcula source_rect e source_snippet a partir de source_anchor e source_evidence antes de auditar.",
    )
    args = ap.parse_args()
    sys.exit(audit_all_decks(recompute=args.recompute))
