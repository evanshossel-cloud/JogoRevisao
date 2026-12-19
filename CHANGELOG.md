# CHANGELOG — Sniper de Lacunas (Jogo Revisão)

Todas as mudanças relevantes deste projeto são documentadas neste arquivo.

---

## [1.4.0] — 2026-12-19 — Nova Matéria: Licitação e Contratos (Lei nº 14.133/2021)
### Adicionado
- Inclusão da 3ª matéria independente **`Licitação e Contratos`** (`subject: "licitacoes"`) a partir de `Materiais/LEI 14133_21 LICITAÇÃO E CONTRATOS - Google Docs.pdf` (99 páginas, zero extrapolação).
- **158 novas questões** em `data/cards_licitacoes.json` organizadas em 9 módulos completos (Arts. 1º a 194, crimes dos arts. 337-E a 337-P do CP, partes vetadas promulgadas e atualizações das Leis nº 14.628/2023 e nº 14.770/2023), todas com coordenadas exatas `[x0, y0, x1, y1]` para abertura e grifo automático no **PDF.js** (cobrindo 86 páginas distintas do PDF e sinalizando automaticamente os trechos destacados em cores no documento original).
- Seletor da 3ª matéria no cabeçalho desktop e no menu mobile com responsividade ajustada sem quebrar linha nem alterar nada do esquema SQLite ou dos progressos salvos de **Evans** e **Carla**.
- Documentação explícita nos arquivos de governança (`HANDOFF.md`, `AGENT_CONTEXT.md` e `tasks.md`) sobre o total de **493 questões / 15 PDFs** e a distinção entre o contador diário das pílulas do topo (`daily_plan.total`: cota do dia, padrão `15` inéditas / teto `25` por matéria) e o acervo integral disponível nas abas `02 Trilha` e `03 Desempenho`.

### Homologado
- **Deploy `dpl_3XgshSYW1HdYc2QaugC5ZPzTzvgb` (commit `6769c41`) validado em produção e confirmado pelo proprietário (Evans) em 2026-12-19**, com 0 erros de runtime e preservação integral dos perfis `Evans` (`387 XP`) e `Carla` (`1.426 XP`).

---

## [1.3.0] — 2026-12-13 — Visualizador PDF.js com Rolagem e Grifo no Local Exato
### Adicionado
- Mapeamento com `PyMuPDF` da **página exata da teoria didática** e das **coordenadas exatas das linhas (`source_rect = [x0, y0, x1, y1]`) + trecho literal (`source_snippet`)** para todas as **335 questões** (`154` páginas únicas em RICD e `94` páginas únicas em Fala & IA).
- Visualizador embutido **Mozilla PDF.js** (`static/vendor/pdfjs/`) com renderização em alta definição, quadro marcador amarelo pulsante sobre o parágrafo/fórmula exato da questão, rolagem automática centralizada no trecho e controles de página (`◀ / ▶`), zoom (`− / +`) e botão **`🎯 Ir ao Trecho`**.
- Suporte a HTTP Range Requests (`206 Partial Content`) e MIME `.mjs` no servidor local `server.py`.

### Corrigido
- Eliminado o bug do `<iframe>` nativo de navegadores Chromium/Mobile que ignorava mudanças apenas no hash `#page=N` ao abrir múltiplas perguntas do mesmo PDF.
- Redirecionadas 164 questões de RICD (que antes caíam no *Resumo Mestre* final) e 99 de Fala & IA para as páginas exatas da explicação principal no corpo da apostila.

---

## [1.2.0] — 2026-12-12 — Produção Online na Vercel & Homologação
### Adicionado
- Deploy em produção na **Vercel** (`https://jogo-revisao.vercel.app`, região `gru1` — São Paulo) integrado automaticamente à branch `main` do GitHub.
- Persistência em nuvem via **Vercel Blob Privado** (`sniper-lacunas-usuarios` / `store_iae1fLLT70rjTD8N`) com snapshots JSON isolados por usuário (`evans` e `carla`) e backup rotativo automático.
- Script `build_vercel.py`, `vercel.json` e entrypoint serverless `api/index.py` servindo a interface e todos os 14 PDFs (incluindo arquivos > 25 MB) pela CDN estática da Vercel.
- Isolamento de usuário por dispositivo/navegador (`localStorage` + cookie `sniper_user` + header `X-Sniper-User`) com janela automática de escolha de perfil no primeiro acesso.
- Notificações nativas no navegador (Web Notification API) e endpoints `/api/backup` (exportação/restauração de estado).
- Governança completa do sistema registrada em `HANDOFF.md`, `tasks.md`, `AGENT_CONTEXT.md` e `CHANGELOG.md`.

### Corrigido
- Fuso horário fixado em Brasília (`UTC-3`) em `engine.py` para manter virada diária à meia-noite local mesmo na nuvem.
- Remoção de UTF-8 BOM em `requirements.txt` para compatibilidade com o builder Python (`uv`) da Vercel.
- Desativação de bloqueio `ssoProtection` na Vercel para permitir acesso público direto pelo link.

### Homologado
- **Teste prático realizado e confirmado funcionando pelo proprietário (Evans) em 2026-12-12** (`dpl_5ZmHNiobDiYXHHy9XKxmSK4TWxVN`, commit `9ba60f2`).

---

## [1.1.0] — 2026-12-12 — Multiusuário (Evans & Carla), Repetição Extra e Reforço de Erros
### Adicionado
- Perfis independentes **Evans** e **Carla** com bancos isolados (`usuarios/evans.db` e `usuarios/carla.db`) e `Atualizar_Sistema.bat` para atualizações sem perda de dados.
- Botão **`🔁 Rever ainda hoje`** (atalho `R`) ao lado de *"Volta amanhã"*, permitindo repetir qualquer questão acertada ainda na sessão do dia sem alterar agendamento, XP ou estatísticas.
- Rota dedicada `POST /api/hesitate` para o botão **`🤔 Chutei / Fiquei na dúvida`** (atalho `D`) com banner laranja, re-teste na sessão atual e reinício no degrau `+1 dia`.
- **Freio de Segurança** permanente nos prazos futuros de questões erradas ou chutadas (intervalos 35% a 55% mais curtos para dobrar a frequência de revisão dos pontos fracos até `17/01/2027`).
- Cota diária mínima reservada de questões inéditas garantindo 100% de cobertura das duas matérias com 5 a 6 revisões médias até a prova.

### Corrigido
- Regra global `[hidden] { display: none !important; }` em `static/styles.css` impedindo exibição indevida de botões/selos ocultos.
- Contenção de largura (`minmax(0, 1fr)`) nos campos e seletores da aba `04 Revisão & Alertas`.

---

## [1.0.0] — 2026-12-12 — Lançamento Local, Design Evans Page Studio + Stitch e 335 Questões
### Adicionado
- Curadoria 100% fiel (zero extrapolação) dos 14 PDFs de `Materiais/`: **182 questões de RICD** e **153 questões de Reconhecimento de Fala, Transcrição e IA**, com abertura direta do PDF na página exata (`#page=N`).
- Interface gamificada em 4 abas limpas (`01 Hoje`, `02 Trilha`, `03 Desempenho`, `04 Revisão & Alertas`) com sistema visual **Evans Page Studio**, layouts **Stitch**, logo oficial da Câmara dos Deputados e linguagem simples sem jargões.
- Modos Revisão Diária em 3 etapas, Desafio 60s, O Que Já Errei, Digitação Franco-Atirador (+40% XP), patentes, ofensivas, conquistas e alertas agendados no Windows (`09:00` e `19:30`).
