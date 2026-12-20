# AGENT_CONTEXT — Sniper de Lacunas (Jogo Revisão)

Resumo rápido:
- Aplicação web e local gamificada de **Revisão Espaçada** para o concurso da **Câmara dos Deputados (`17/01/2027`)**, cobrindo **3 matérias independentes (493 questões no total, extraídas dos 15 PDFs de `Materiais/`)**:
  1. **Regimento Interno (RICD):** `182` questões (`data/cards_ricd.json`)
  2. **Reconhecimento de Fala, Transcrição e IA:** `153` questões (`data/cards_fala_ia.json`)
  3. **Licitação e Contratos (Lei nº 14.133/2021):** `158` questões (`data/cards_licitacoes.json`)
- Produção online ativa e homologada pelo proprietário em: `https://jogo-revisao.vercel.app` (Projeto Vercel `prj_SWFEKFmx86ydlb7FZKDgt3aZ6eSS`, conectado a `github.com/evanshossel-cloud/JogoRevisao`).
- Persistência online em **Vercel Blob Privado** (`sniper-lacunas-usuarios`, região `gru1`) e persistência local em SQLite (`usuarios/evans.db` e `usuarios/carla.db`).
- **Nota de UI importante:** O contador numérico exibido nas pílulas de matéria no topo (`#pill-count-*`) representa a **dose programada para o treino de HOJE** (`daily_plan.total`: revisões vencidas hoje + até `new_cards_per_day` inéditas, limitado a `daily_goal_per_subject` — padrão `15` novas / `25` totais por dia por matéria), e **não** o total do banco (`182`, `153` e `158`), que aparece integralmente nas abas `02 Trilha` e `03 Desempenho`.

Leia antes de alterar qualquer coisa:
1. `HANDOFF.md`
2. `tasks.md`
3. `CHANGELOG.md`
4. `README.md`

Regras obrigatórias para futuros agentes:
- **Zero Extrapolação de Conteúdo + Coordenadas PDF.js Auditáveis (`auditar_fontes_pdf.py`):** Nunca adicionar perguntas, conceitos, prazos ou fórmulas de fontes externas. Todo cartão em `data/cards_*.json` deve existir literalmente nos PDFs de `Materiais/` com `source_pdf`, `source_page` (estritamente dentro da seção teórica/legal), dupla âncora literal (`source_anchor` no início da regra e `source_evidence` na linha da resposta), `source_rect` (`[x0, y0, x1, y1]` normalizado `0..1` cobrindo de `source_anchor` até `source_evidence`) e `source_snippet` exatos. **Sempre executar `.\.venv\Scripts\python.exe auditar_fontes_pdf.py` antes de qualquer commit/deploy (exigido `493/493` aprovados com `0` erros).**
- **Proteção Absoluta do Banco e do Progresso (`Evans` e `Carla`):** Nunca alterar o esquema das tabelas SQLite de forma destrutiva nem misturar, resetar ou sobrescrever o progresso de `evans` ou `carla` (nem em `usuarios/*.db` localmente, nem nos snapshots `sniper-state/{uid}/` do Vercel Blob). Novas matérias usam a coluna genérica `cards.subject` já existente.
- **Linguagem Simples na Interface:** Manter todos os textos de interface claros, objetivos e autoexplicativos para qualquer pessoa leiga (sem jargões acadêmicos).
- **Paridade Híbrida (Local + Vercel):** Qualquer mudança em `engine.py`, `server.py` ou `static/*` deve continuar funcionando tanto localmente via `Iniciar_Jogo_Revisao.bat` (`127.0.0.1:8765`) quanto na Vercel (`api/index.py` + `build_vercel.py` -> `public/`).
- **Fuso Horário e Encoding:** Usar sempre `today_brt()` / `now_brt()` (`UTC-3`) em `engine.py` e nunca salvar `requirements.txt` ou `vercel.json` com UTF-8 BOM.
- **Governança:** Sempre atualizar `tasks.md`, `CHANGELOG.md` e `HANDOFF.md` após novas entregas ou homologações.

Comandos úteis:
- Rodar local: `Iniciar_Jogo_Revisao.bat` ou `.\.venv\Scripts\python.exe server.py`
- Auditar 100% das fontes e coordenadas PDF (padrão comercial): `.\.venv\Scripts\python.exe auditar_fontes_pdf.py` (ou `--recompute` após editar âncoras)
- Validar sintaxe JS: `node --check static/app.js` e `node --check static/efeitos.js`
- Testar empacotamento Vercel localmente: `.\.venv\Scripts\python.exe build_vercel.py` (remover `public/` depois do teste)
- Publicar atualização online: `git push origin main` (deploy automático na Vercel)
