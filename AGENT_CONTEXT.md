# AGENT_CONTEXT — Sniper de Lacunas (Jogo Revisão)

Resumo rápido:
- Aplicação web e local gamificada de **Revisão Espaçada** para o concurso da **Câmara dos Deputados (`17/01/2027`)**, cobrindo **Regimento Interno (182 questões)** e **Reconhecimento de Fala, Transcrição e IA (153 questões)**.
- Produção online ativa e homologada pelo proprietário em: `https://jogo-revisao.vercel.app` (Projeto Vercel `prj_SWFEKFmx86ydlb7FZKDgt3aZ6eSS`, conectado a `github.com/evanshossel-cloud/JogoRevisao`).
- Persistência online em **Vercel Blob Privado** (`sniper-lacunas-usuarios`, região `gru1`) e persistência local em SQLite (`usuarios/evans.db` e `usuarios/carla.db`).

Leia antes de alterar qualquer coisa:
1. `HANDOFF.md`
2. `tasks.md`
3. `CHANGELOG.md`
4. `README.md`

Regras obrigatórias para futuros agentes:
- **Zero Extrapolação de Conteúdo:** Nunca adicionar perguntas, conceitos, prazos ou fórmulas de fontes externas. Todo cartão em `data/cards_*.json` deve existir literalmente nos PDFs de `Materiais/` com `source_pdf` e `source_page` exatos.
- **Proteção Absoluta do Progresso (`Evans` e `Carla`):** Nunca misturar, resetar ou sobrescrever o progresso de `evans` ou `carla` (nem em `usuarios/*.db` localmente, nem nos snapshots `sniper-state/{uid}/` do Vercel Blob).
- **Linguagem Simples na Interface:** Manter todos os textos de interface claros, objetivos e autoexplicativos para qualquer pessoa leiga (sem jargões acadêmicos).
- **Paridade Híbrida (Local + Vercel):** Qualquer mudança em `engine.py`, `server.py` ou `static/*` deve continuar funcionando tanto localmente via `Iniciar_Jogo_Revisao.bat` (`127.0.0.1:8765`) quanto na Vercel (`api/index.py` + `build_vercel.py` -> `public/`).
- **Fuso Horário e Encoding:** Usar sempre `today_brt()` / `now_brt()` (`UTC-3`) em `engine.py` e nunca salvar `requirements.txt` ou `vercel.json` com UTF-8 BOM.
- **Governança:** Sempre atualizar `tasks.md`, `CHANGELOG.md` e `HANDOFF.md` após novas entregas ou homologações.

Comandos úteis:
- Rodar local: `Iniciar_Jogo_Revisao.bat` ou `.\.venv\Scripts\python.exe server.py`
- Validar sintaxe JS: `node --check static/app.js` e `node --check static/efeitos.js`
- Testar empacotamento Vercel localmente: `.\.venv\Scripts\python.exe build_vercel.py` (remover `public/` depois do teste)
- Publicar atualização online: `git push origin main` (deploy automático na Vercel)
