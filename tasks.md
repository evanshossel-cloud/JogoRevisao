# Tasks — Sniper de Lacunas (Jogo Revisão · Câmara dos Deputados)

Última atualização: `2026-12-20`

Este arquivo acompanha o estado objetivo das entregas, correções e homologações do projeto. Os detalhes arquiteturais e operacionais estão em `HANDOFF.md` e o histórico de versões em `CHANGELOG.md`.

---

## Auditoria Comercial 100% Determinística de Fontes PDF (493/493 Questões) — 2026-12-20

- [x] Auditar linha a linha todas as **493 questões** nos **15 PDFs** (`182` RICD, `153` Fala & IA e `158` Licitação e Contratos), eliminando 100% dos apontamentos por aproximação heurística.
- [x] Gravar **dupla âncora literal verificável** (`source_anchor` no início da regra/artigo e `source_evidence` na linha/trecho exato que comprova a resposta) em todas as 493 questões, corrigindo **75 páginas em RICD**, **77 páginas em Fala & IA** e **5 páginas + expansão completa de incisos em Licitação e Contratos**.
- [x] Construir o validador e compilador geométrico **`auditar_fontes_pdf.py`** (bloqueia Capa, Sumário, Lista de Questões, Questões Comentadas, Simulado, Gabarito, blocos `(CESPE`/`(INÉDITA`/`QUESTÃO autoral`, desvios de capítulo e caixas que cortam a resposta; aprovado em **493/493 com 0 erros**).
- [x] Refinar centralização instantânea + reposicionamento inteligente do selo `🎯 Trecho desta questão` no topo da página no visualizador **PDF.js** (`static/app.js` e `static/styles.css`).
- [x] Publicar em produção na Vercel (`https://jogo-revisao.vercel.app`) sem tocar no banco de dados e preservando 100% do progresso de `Evans` e `Carla`.

---

## Nova Matéria: Licitação e Contratos (Lei nº 14.133/2021) — 2026-12-19

- [x] Ler integralmente as 99 páginas de `Materiais/LEI 14133_21 LICITAÇÃO E CONTRATOS - Google Docs.pdf` (zero extrapolação externa).
- [x] Curar e validar **158 questões** em `data/cards_licitacoes.json` distribuídas em 9 módulos (Arts. 1º a 194 + partes vetadas promulgadas + Leis nº 14.628/2023 e nº 14.770/2023), com mapeamento `PyMuPDF` exato de página (`source_page`), retângulo das linhas (`source_rect`) e trecho literal (`source_snippet`).
- [x] Integrar a 3ª matéria **`Licitação e Contratos`** em `engine.py`, `static/index.html`, `static/app.js`, `static/styles.css`, `alertas_windows.py`, `server.py` e `sync_materiais.py` **sem nenhuma alteração de estrutura no banco de dados** e **preservando 100% dos progressos de `Evans` e `Carla`**.
- [x] Commitar e publicar em produção na Vercel (`https://jogo-revisao.vercel.app`, deploy `dpl_3XgshSYW1HdYc2QaugC5ZPzTzvgb`, commit `6769c41`) validando entrega `200 OK` do novo PDF e integridade intacta dos perfis na nuvem (`Evans`: `387 XP`, `13/182` RICD; `Carla`: `1.426 XP`, `26/182` RICD e `17/153` Fala & IA).
- [x] Documentar em `HANDOFF.md` e `AGENT_CONTEXT.md` a regra de exibição dos contadores diários do topo (`daily_plan.total`: dose diária de até `15` novas / `25` totais por matéria) vs banco integral (**493 questões**: `182` RICD + `153` Fala & IA + `158` Licitação e Contratos).
- [x] **Entrega conferida e aprovada pelo proprietário (Evans) em 2026-12-19.**

---

## Precisão de Página e Grifo no Local Exato do PDF (PDF.js + PyMuPDF) — 2026-12-13

- [x] Auditar os 14 PDFs com `PyMuPDF` identificando limites entre corpo teórico didático e seções finais de resumo/gabarito.
- [x] Mapear página teórica exata (`source_page`), retângulo normalizado das linhas (`source_rect`) e trecho literal (`source_snippet`) em 100% das **335 questões** (`cards_ricd.json` e `cards_fala_ia.json`).
- [x] Substituir `<iframe>` nativo (que travava na mesma página ao mudar apenas `#page=`) pelo motor **PDF.js** local (`static/vendor/pdfjs/`) com destaque visual amarelo e rolagem automática até o parágrafo exato da apostila.
- [x] Adicionar suporte a `206 Partial Content` (Range Requests) e MIME `.mjs` em `server.py` e cópia recursiva em `build_vercel.py`.
- [x] Publicar e validar entrega em produção na Vercel (`https://jogo-revisao.vercel.app`) sem afetar dados dos perfis `Evans` e `Carla`.

---

## Homologação e Deploy Online na Vercel — 2026-12-12

- [x] Conectar plugin/MCP oficial da Vercel ao projeto `jogo-revisao` (`prj_SWFEKFmx86ydlb7FZKDgt3aZ6eSS`).
- [x] Provisionar banco persistente privado `sniper-lacunas-usuarios` (`store_iae1fLLT70rjTD8N`) no **Vercel Blob** na região São Paulo (`gru1`).
- [x] Desativar bloqueio de login SSO da Vercel (`ssoProtection: null`) para acesso direto da Carla pelo link público.
- [x] Criar `build_vercel.py`, `vercel.json` e `api/index.py` servindo interface e os 14 PDFs (incluindo apostila de 25 MB) via CDN estática da Vercel.
- [x] Implementar sincronização automática de snapshots JSON por usuário (`sniper-state/evans/` e `sniper-state/carla/`) no Vercel Blob com backup rotativo.
- [x] Travar cálculo de datas de revisão no fuso horário de Brasília (`UTC-3`) para evitar virada antecipada às 21h em servidores UTC.
- [x] Isolar seleção de perfil por dispositivo via `localStorage` + cookie `sniper_user` + header `X-Sniper-User` e modal automático no 1º acesso.
- [x] Migrar progresso inicial do perfil `Evans` (`301 XP`, `11` cartões vistos) para a nuvem mantendo o perfil `Carla` 100% zerado (`0 XP`, `335` inéditas).
- [x] Corrigir `requirements.txt` removendo UTF-8 BOM e publicar commit `9ba60f2` em `main` (`READY` em produção: `https://jogo-revisao.vercel.app`).
- [x] Verificar logs de runtime em produção (`0` erros) e entrega `200 OK` dos PDFs na CDN.
- [x] **Teste funcional em produção realizado e confirmado com sucesso pelo proprietário (Evans) em 2026-12-12.**

---

## Perfis Separados (Evans & Carla), Repetição Extra no Dia e GitHub — 2026-12-12

- [x] Adicionar botão **`🔁 Rever ainda hoje`** (atalho `R`) dentro da barra verde ao lado de *"Volta amanhã"*, repetindo a questão na sessão atual sem alterar nada no banco, XP ou agendamento.
- [x] Separar bancos de dados locais por usuário em `usuarios/evans.db` e `usuarios/carla.db` com migração automática sem perda de dados.
- [x] Adicionar seletor rápido de perfil `👤 Evans / Carla` no topo da interface e drawer mobile.
- [x] Proteger `*.db` e `usuarios/` no `.gitignore` e criar `Atualizar_Sistema.bat` para atualizações seguras sem tocar no progresso estudado.
- [x] Publicar repositório completo (código + 335 cartões + 14 PDFs de `Materiais/`) em `https://github.com/evanshossel-cloud/JogoRevisao`.

---

## Calibração de Repetição Espaçada, Lógica de Erros e Botão de Dúvida — 2026-12-12

- [x] Garantir cota mínima diária de perguntas inéditas em `build_daily_neuro_plan` para cobrir 100% das 335 questões com média de 5 a 6 repetições até `17/01/2027`.
- [x] Corrigir regra CSS `[hidden] { display: none !important; }` e criar rota dedicada `POST /api/hesitate` para o botão **`🤔 Chutei / Fiquei na dúvida`** (atalho `D`) com feedback visual laranja imediato e re-teste na sessão.
- [x] Impedir que o re-teste no mesmo dia (`is_requeue=True`) pule a revisão obrigatória do dia seguinte (`reps` mantido em `0`).
- [x] Implementar **Freio de Segurança** nos intervalos futuros de questões erradas ou chutadas (prazos 35% a 55% menores para aparecerem muito mais vezes até a prova).

---

## Redesign Visual (Evans Page Studio + Stitch) e Clareza de Textos — 2026-12-12

- [x] Reconstruir interface em 4 abas limpas (`01 Hoje`, `02 Trilha`, `03 Desempenho`, `04 Revisão & Alertas`) eliminando poluição visual.
- [x] Integrar tokens, 6 paletas Claro/Escuro e efeitos táteis de clique da skill **Evans Page Studio**.
- [x] Inserir marca oficial da Câmara dos Deputados (`static/logo-camara.png`) no cabeçalho ao lado de *"Sniper de Lacunas"*.
- [x] Corrigir contenção de grid (`minmax(0, 1fr)` / `min-width: 0`) nos selects da aba `04` e traduzir todos os rótulos para português simples e autoexplicativo.

---

## Base de Conteúdo (Zero Extrapolação) e Motor Local Inicial — 2026-12-12

- [x] Ler integralmente os 14 PDFs da pasta `Materiais/` e curar `182` cartões de RICD + `153` cartões de Fala, Transcrição & IA com validação 100% fiel às páginas originais.
- [x] Construir motor local Python + SQLite (`engine.py`, `server.py`), alertas agendados do Windows (`alertas_windows.py`), leitor de PDFs novos (`sync_materiais.py`) e inicializador portátil (`Iniciar_Jogo_Revisao.bat`).

---

## Backlog Opcional / Próximas Evoluções (Sob Demanda)

- [ ] Adicionar novas aulas de RICD (ex.: Aulas 09 e 10) caso novos PDFs sejam incluídos futuramente em `Materiais/`.
- [ ] (Opcional) Adicionar manifesto PWA (`manifest.webmanifest` + ícone instalável) para atalho de aplicativo na tela inicial do celular/Windows.
- [ ] (Opcional) Adicionar PIN simples de 4 dígitos por perfil caso queiram trava extra ao trocar entre `Evans` e `Carla`.
