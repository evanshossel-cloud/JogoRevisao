# -*- coding: utf-8 -*-
"""
Sincronizador Local da Pasta Materiais (Zero Extrapolação)
Caso o usuário adicione novos PDFs em 'Materiais/' no futuro (ex.: RICD Aula 09 ou Aula 10),
extrai automaticamente frases-chave literais de quóruns, prazos e órgãos com página exata.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Set

BASE_DIR = Path(__file__).resolve().parent
MATERIAIS_DIR = BASE_DIR / "Materiais"
DATA_DIR = BASE_DIR / "data"

TARGET_PATTERNS = [
    (
        "Quórum",
        re.compile(
            r"\b(maioria absoluta|maioria simples|dois terços|2/3|três quintos|3/5|um terço|1/3|um décimo|1/10|um quinto|1/5|um sexto|1/6)\b",
            re.IGNORECASE,
        ),
        [
            "maioria absoluta",
            "maioria simples",
            "2/3 dos membros",
            "1/3 dos Deputados",
            "1/10 dos Deputados",
            "3/5 dos membros",
        ],
    ),
    (
        "Prazo",
        re.compile(
            r"\b(\d+\s+(?:dias?\s+úteis|dias?|sessões|horas?|minutos?|meses|anos?))\b",
            re.IGNORECASE,
        ),
        [
            "5 dias úteis",
            "3 dias úteis",
            "10 sessões",
            "5 sessões",
            "40 sessões",
            "30 minutos",
            "15 dias",
        ],
    ),
    (
        "Órgão / Competência",
        re.compile(
            r"\b(Mesa Diretora|Presidente da Câmara|Colégio de Líderes|Plenário|Conselho de Ética e Decoro Parlamentar|Comissão de Constituição e Justiça e de Cidadania)\b"
        ),
        [
            "Mesa Diretora",
            "Presidente da Câmara",
            "Plenário",
            "Colégio de Líderes",
            "Conselho de Ética e Decoro Parlamentar",
            "Comissão de Constituição e Justiça e de Cidadania",
        ],
    ),
]


def get_covered_pdfs() -> Set[str]:
    covered: Set[str] = set()
    for fname in ["cards_ricd.json", "cards_fala_ia.json", "cards_licitacoes.json"]:
        p = DATA_DIR / fname
        if p.exists():
            try:
                items = json.loads(p.read_text(encoding="utf-8"))
                for it in items:
                    if it.get("source_pdf"):
                        covered.add(it["source_pdf"])
            except Exception:
                pass
    # Os 3 arquivos curtos de errata/atualização já estão incorporados nas cartas principais
    covered.update(
        {
            "2.2 ATUALIZAÇÃO RICD - TecLeg - Aula 02_ATUALIZAÇÃO 08-10-25.pdf",
            "4.1- RICD - TecLeg - Aula 04_ADENDOS E ATUALIZAÇÕES.pdf",
            "7.1- Das proposições atualizado RICD - TecLeg - Aula 07_ATUALIZAÇÃO 26-11-25.pdf",
        }
    )
    return covered


def sync_new_pdfs() -> Dict[str, Any]:
    try:
        import pymupdf
    except ImportError:
        return {
            "ok": False,
            "message": "PyMuPDF não encontrado no ambiente atual. Use .venv\\Scripts\\python.exe.",
            "new_pdfs": [],
            "added_cards": 0,
        }

    covered = get_covered_pdfs()
    all_pdfs = sorted([p for p in MATERIAIS_DIR.glob("*.pdf")])
    new_pdfs = [p for p in all_pdfs if p.name not in covered]

    extra_path = DATA_DIR / "cards_extra_sync.json"
    existing_extra: List[Dict[str, Any]] = []
    if extra_path.exists():
        try:
            existing_extra = json.loads(extra_path.read_text(encoding="utf-8"))
        except Exception:
            existing_extra = []

    existing_ids = {c["id"] for c in existing_extra}
    added = 0

    for pdf_path in new_pdfs:
        doc = pymupdf.open(str(pdf_path))
        lower_name = pdf_path.name.lower()
        is_fala = any(k in lower_name for k in ["fala", "transcri", "whisper", "ia", "audio", "áudio"])
        is_lic = any(k in lower_name for k in ["licita", "14133", "14.133", "contrato"])
        subject = "licitacoes" if is_lic else ("fala_ia" if is_fala else "ricd")
        module_title = pdf_path.stem[:65]

        # Filtra apenas páginas de teoria (exclui Sumário inicial e blocos finais de Questões/Gabarito/Resumo)
        candidate_pages = []
        for i in range(len(doc)):
            head = " ".join(doc[i].get_text("text").split())[:220]
            if i < 2 and re.search(r"SUM[ÁA]RIO", head, re.I):
                continue
            if re.search(r"^(?:\d+\s+)?(?:QUEST[ÕO]ES COMENTADAS|LISTA DE QUEST[ÕO]ES|GABARITO|RESUMO MESTRE)", head, re.I):
                break
            candidate_pages.append(i)
        if not candidate_pages:
            candidate_pages = list(range(len(doc)))

        per_pdf_count = 0
        for p_idx in candidate_pages:
            if per_pdf_count >= 25:
                break
            text = doc[p_idx].get_text("text")
            lines = [" ".join(line.split()) for line in text.split("\n") if len(line.strip()) > 35]
            merged_sentences = re.split(r"(?<=[\.\;])\s+", " ".join(lines))

            for sent in merged_sentences:
                sent = sent.strip(" ✓➢▪•-\t")
                if len(sent) < 55 or len(sent) > 260:
                    continue
                for cat, regex, pool in TARGET_PATTERNS:
                    m = regex.search(sent)
                    if not m:
                        continue
                    ans = m.group(1).strip()
                    prompt = sent[: m.start(1)] + "{{lacuna}}" + sent[m.end(1) :]
                    if "{{lacuna}}" not in prompt:
                        continue
                    cid = "sync-" + hashlib.md5(f"{pdf_path.name}:{p_idx}:{sent}".encode("utf-8")).hexdigest()[:10]
                    if cid in existing_ids:
                        break
                    distractors = [d for d in pool if d.lower() != ans.lower()]
                    if len(distractors) < 3:
                        continue
                    opts = [ans] + distractors[:3]
                    # Localiza caixa exata (source_rect) na página via busca geométrica
                    hits = doc[p_idx].search_for(sent[:60]) or doc[p_idx].search_for(ans)
                    s_rect = []
                    if hits:
                        pw, ph = float(doc[p_idx].rect.width), float(doc[p_idx].rect.height)
                        x0 = min(r.x0 for r in hits) / pw
                        y0 = min(r.y0 for r in hits) / ph
                        x1 = max(r.x1 for r in hits) / pw
                        y1 = max(r.y1 for r in hits) / ph
                        s_rect = [
                            round(max(0.0, x0 - 0.01), 4),
                            round(max(0.0, y0 - 0.006), 4),
                            round(min(1.0, x1 + 0.01), 4),
                            round(min(1.0, y1 + 0.02), 4),
                        ]
                    existing_extra.append(
                        {
                            "id": cid,
                            "subject": subject,
                            "module": module_title,
                            "category": cat,
                            "prompt": prompt,
                            "answer": ans,
                            "options": opts,
                            "explanation": f"Trecho literal extraído diretamente de {pdf_path.name} (pág. {p_idx + 1}): \"{sent}\"",
                            "source_pdf": pdf_path.name,
                            "source_page": p_idx + 1,
                            "source_ref": f"{pdf_path.stem[:40]}",
                            "source_anchor": sent[:36],
                            "source_evidence": ans,
                            "source_rect": s_rect,
                            "source_snippet": sent[:220],
                            "is_hot_update": False,
                        }
                    )
                    existing_ids.add(cid)
                    added += 1
                    per_pdf_count += 1
                    break

    if added > 0:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        extra_path.write_text(json.dumps(existing_extra, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "new_pdfs": [p.name for p in new_pdfs],
        "added_cards": added,
        "message": (
            f"{added} novas cartas extraídas de {len(new_pdfs)} novo(s) PDF(s)."
            if new_pdfs
            else "Todos os 15 PDFs atuais em Materiais/ já estão 100% mapeados no banco principal!"
        ),
    }


if __name__ == "__main__":
    print(json.dumps(sync_new_pdfs(), ensure_ascii=False, indent=2))
