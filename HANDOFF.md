# HANDOFF — Sniper de Lacunas (Jogo Revisão · Câmara dos Deputados)

> **Estado atualizado em 2026-12-20:** Auditoria determinística de nível comercial (**`auditar_fontes_pdf.py`**) implantada com **dupla âncora literal verificável** (`source_anchor` + `source_evidence`) em **100% das 493 questões** nos **15 PDFs** (`182` RICD + `153` Fala & IA + `158` Licitações), corrigindo `157` páginas e recalculando geometricamente todas as caixas `[x0, y0, x1, y1]` no **PDF.js** para eliminar qualquer queda em listas de exercícios, gabaritos, capítulos vizinhos ou corte do inciso da resposta, mantendo **zero alteração de esquema no banco** e **100% dos progressos de Evans e Carla intactos**.

> **Documento de passagem de contexto completo para IAs e desenvolvedores.**
> - Última atualização: `2026-12-20`
> - Contexto rápido e regras para agentes: `AGENT_CONTEXT.md`
> - Tarefas concluídas, homologações e backlog: `tasks.md`
> - Histórico de versões: `CHANGELOG.md`

---

## 1. O Que É Este Projeto

**Sniper de Lacunas** é um sistema gamificado de **evocação ativa e repetição espaçada** desenvolvido sob medida para as revisões até a prova da **Câmara dos Deputados (`17/01/2027`)** — cargo *Analista Legislativo (Registro e Redação / CEBRASPE)*.

- **Regra Inegociável de Conteúdo (Zero Extrapolação):** 100% das **493 questões** foram extraídas exclusivamente dos **15 PDFs locais** da pasta `Materiais/`, com citação exata da página e botão **`📖 Ver no PDF`** que abre o documento original com rolagem automática e grifo amarelo no trecho exato.
- **Matérias Separadas:**
  1. **Regimento Interno da Câmara dos Deputados (RICD):** `182` cartões validados (`data/cards_ricd.json`) cobrindo as Aulas `01` a `08`, `12 (Aula 11)` e as 3 atualizações regimentais (`2.2`, `4.1`, `7.1`).
  2. **Reconhecimento de Fala, Transcrição e Inteligência Artificial:** `153` cartões validados (`data/cards_fala_ia.json`) cobrindo os 12 capítulos da Apostila Definitiva e o material complementar de revisão.
  3. **Licitação e Contratos (Lei nº 14.133/2021):** `158` cartões validados (`data/cards_licitacoes.json`) cobrindo todos os 9 módulos (Arts. 1º a 194, partes vetadas promulgadas e atualizações das Leis nº 14.628/2023 e nº 14.770/2023) de `LEI 14133_21 LICITAÇÃO E CONTRATOS - Google Docs.pdf`.
- **Repositório GitHub:** `https://github.com/evanshossel-cloud/JogoRevisao`
- **URL de Produção (Vercel):** `https://jogo-revisao.vercel.app`
- **ID do Projeto Vercel:** `prj_SWFEKFmx86ydlb7FZKDgt3aZ6eSS` (Team: `team_EqmYsdojEX1OatGfgRmoFBVR` / `evanshossel-2253s-projects`)
- **Armazenamento Cloud:** Vercel Blob Privado `sniper-lacunas-usuarios` (`store_iae1fLLT70rjTD8N`, região `gru1`, variável `BLOB_READ_WRITE_TOKEN` configurada em `production`, `preview` e `development`).

---

## 2. Funcionalidades Implementadas e Homologadas

### ✅ Interface em 4 Abas Limpas (`static/index.html`, `static/styles.css`, `static/tokens.css`, `static/efeitos.js`)
- Design construído com o sistema visual **Evans Page Studio** + arquitetura minimalista gerada via **Stitch**, com logo oficial da Câmara dos Deputados (`static/logo-camara.png`) no cabeçalho.
- **Linguagem 100% simples e autoexplicativa** (sem jargões técnicos).
- Efeitos táteis interativos: ondas *ripple* no clique, física de pressão, *spotlight* nos cards, magnetismo nos CTAs principais, partículas de acerto, 6 paletas de cores, modo Claro/Escuro e efeitos sonoros sintetizados via Web Audio API.
- **4 Abas:**
  - `01 Hoje`: revisão diária já montada automaticamente em 3 etapas + atalhos para **Desafio 60s** e **O Que Já Errei**.
  - `02 Trilha`: filtro rápido por categoria (Quóruns, Prazos, Órgãos, Fórmulas/WER, Arquiteturas, etc.) e treino individual por Aula/Capítulo.
  - `03 Desempenho`: patente atual, barra de XP, ofensiva diária, escudos de recesso, previsão de 7 dias e mural de 12 conquistas.
  - `04 Revisão & Alertas`: escolha de perfil de repetição espaçada (ou personalização livre dos dias), horários de alerta, aparência visual e sincronização da pasta `Materiais/`.
- **Contador das Pílulas de Matéria no Topo (`#pill-count-ricd`, `#pill-count-fala`, `#pill-count-licitacoes`):** exibe exclusivamente a **dose diária programada para HOJE** (`daily_plan.total`), calculada a partir das revisões vencendo hoje somadas à cota diária de inéditas (`new_cards_per_day`, padrão `15`), respeitando o teto diário por matéria (`daily_goal_per_subject`, padrão `25`). O total integral do banco (`182` em RICD, `153` em Fala & IA e `158` em Licitação e Contratos = **493 questões**) é exibido por módulo e no acumulado das abas `02 Trilha` e `03 Desempenho`.

### ✅ Motor de Repetição Espaçada & Lógica Reforçada de Erros (`engine.py`)
- **Fuso Horário Travado em Brasília (`UTC-3`):** `today_brt()` e `now_brt()` garantem virada de dia à meia-noite de Brasília mesmo rodando em containers Linux UTC na Vercel.
- **Cota Diária Garantida de Inéditas:** `build_daily_neuro_plan()` reserva cota mínima diária de inéditas (`intro_window = max(1, days_remaining - 14)`) para que 100% das **493 questões** das 3 matérias entrem gradualmente a tempo e se repitam múltiplas vezes até `17/01/2027` sem despejar todo o banco num único dia.
- **Diferenciação Real entre Acertos, Chutes e Erros:**
  - **Acerto confiante (sem histórico de erro):** segue os degraus configurados (`1 → 3 → 7 → 14 → 21 dias`, com aceleração automática na reta final para `17/01/2027`).
  - **Botão `🤔 Chutei / Fiquei na dúvida` (atalho `D`):** endpoint dedicado `POST /api/hesitate` reclassifica a resposta sem duplicar XP nem inflar revisões, muda o banner para laranja, acende o selo `🛡️ Vai Repetir Mais`, recoloca a questão +4 posições à frente na sessão atual, zera `reps=0`, agenda retorno obrigatório em `+1 dia` e reduz os intervalos futuros para **65%** do normal.
  - **Erro (`correct=False`):** recoloca a questão +4 posições à frente na sessão de hoje (`is_requeue=True` mantém `reps=0` para não pular a cobrança real do dia seguinte), volta no topo da fila amanhã (*Fase 01*) e aplica **Freio de Segurança** permanente nos prazos futuros (**60%** dos dias com 1 erro; **45%** dos dias com 2+ erros — fazendo questões erradas aparecerem quase o **dobro de vezes** até a prova).
  - **Botão `🔁 Rever ainda hoje` (atalho `R`):** exibido dentro da barra verde ao lado de *"Volta amanhã / em X dias"*; insere uma cópia `_extraTodayOnly: true` +4 posições à frente na fila da sessão atual **sem chamar `/api/review` e sem alterar absolutamente nada na lógica, data agendada, XP ou estatísticas do banco**.

### ✅ Multiusuário Isolado (`Evans` e `Carla`) & Atualizações Seguras
- **Dois perfis independentes (`USERS_CATALOG`):** `evans` e `carla`.
- **Isolamento por Dispositivo/Navegador:** cada dispositivo salva sua escolha em `localStorage` (`sniper-user`) e cookie `sniper_user` (enviado também via header `X-Sniper-User`). Ao abrir `https://jogo-revisao.vercel.app` pela 1ª vez em um computador ou celular novo, o modal nativo `<dialog id="user-dialog">` pergunta **"👤 Quem está estudando neste dispositivo?"**. Assim, **Evans** e **Carla** podem usar o mesmo link simultaneamente sem nunca misturar sessões ou estatísticas.
- **Persistência Híbrida:**
  - **Na Vercel (`IS_VERCEL=True`):** SQLite rápido em `/tmp/sniper_usuarios/{uid}.db` sincronizado automaticamente a cada leitura/gravação com snapshots JSON versionados (`sniper-state/{uid}/v_<timestamp>.json`, mantendo backup rotativo dos 2 mais recentes) no **Vercel Blob Privado** (`sniper-lacunas-usuarios`). Isso evita qualquer cache obsoleto de CDN e preserva 100% do progresso a cada novo deploy.
  - **No Windows Local (`IS_VERCEL=False`):** arquivos isolados `usuarios/evans.db` e `usuarios/carla.db` (protegidos no `.gitignore` para nunca serem sobrescritos por `git pull` ou `Atualizar_Sistema.bat`).

### ✅ Entrega de PDFs e Alertas
- **PDFs na Vercel:** `build_vercel.py` copia `static/*` para `public/` e `Materiais/*.pdf` para `public/materiais/` durante o build, servindo todos os **15 PDFs** (incluindo a apostila de 25,1 MB e a Lei nº 14.133/2021 de 99 páginas) direto pela CDN estática da Vercel (sem esbarrar no limite de 4,5 MB de payload de Serverless Functions) e mantendo a pasta `Materiais/` única no repositório Git.
- **Alertas:** no Windows local usa Agendador de Tarefas (`schtasks.exe`) + Toast WinRT (`alertas_windows.py`); na versão online dispara Web Notifications nativas do navegador + sinal sonoro nos horários configurados.

---

## 3. Estrutura de Arquivos do Sistema

```text
Jogo Revisão/
├── api/
│   └── index.py               # Entrypoint Serverless Python da Vercel (handler -> SniperRequestHandler)
├── data/
│   ├── cards_ricd.json        # 182 questões de lacuna validadas de Regimento Interno
│   ├── cards_fala_ia.json     # 153 questões de lacuna validadas de Fala, Transcrição e IA
│   └── cards_licitacoes.json  # 158 questões de lacuna validadas de Licitação e Contratos (Lei 14.133/21)
├── Materiais/                 # 15 PDFs originais do estudo (fonte única, zero extrapolação)
├── static/
│   ├── index.html             # Interface de 4 abas + Arena Sniper + Modais nativos <dialog>
│   ├── styles.css             # Layout responsivo, Bento Grid e Arena (sem overflow)
│   ├── tokens.css             # Tokens visuais e 6 paletas Claro/Escuro (Evans Page Studio)
│   ├── efeitos.js             # Ripple, spotlight, magnetismo, partículas e Web Audio SFX
│   ├── app.js                 # Estado da aplicação, Arena, multiusuário e alertas navegador
│   └── logo-camara.png        # Marca oficial da Câmara dos Deputados no topo
├── usuarios/                  # [Ignorado no Git] Bancos locais evans.db e carla.db
├── alertas_windows.py         # Notificações Toast WinRT e tarefas diárias no Windows (schtasks)
├── Atualizar_Sistema.bat      # Atualizador local seguro via git pull (preserva usuarios/)
├── auditar_fontes_pdf.py      # Validador e compilador determinístico comercial de páginas/âncoras PDF (493/493)
├── build_vercel.py            # Empacotador de build da Vercel (monta public/ e public/materiais/)
├── engine.py                  # Motor SRS, gamificação, perfis isolados e sync Vercel Blob
├── Iniciar_Jogo_Revisao.bat   # Inicializador local portátil 1-clique (http://127.0.0.1:8765)
├── requirements.txt           # Dependência enxuta para runtime Vercel (vercel>=0.13.6, sem BOM)
├── server.py                  # Servidor HTTP local + roteador API compartilhado com a Vercel
├── sync_materiais.py          # Leitor opcional de novos PDFs adicionados localmente em Materiais/
├── vercel.json                # Configuração de build, outputDirectory, excludeFiles e rewrites /api/*
├── AGENT_CONTEXT.md           # Guia rápido e restrições obrigatórias para futuros agentes de IA
├── CHANGELOG.md               # Histórico cronológico de entregas e homologações
├── HANDOFF.md                 # Este documento completo de arquitetura e estado operacional
├── README.md                  # Visão geral e instruções rápidas de uso online e local
└── tasks.md                   # Checklist auditável de tarefas concluídas, testes e backlog
```

---

## 4. Endpoints da API (`server.py` / `api/index.py`)

| Método | Rota | Função |
|--------|------|--------|
| `GET` | `/api/dashboard` | Retorna painel completo, plano diário de 3 etapas, previsão 7d e conquistas do usuário ativo (`X-Sniper-User` / cookie `sniper_user`). |
| `GET` | `/api/session` | Gera fila de cartões (`mode=daily`, `sprint`, `blind_spots`, `new_boost`, `practice`). |
| `POST` | `/api/review` | Registra resposta, calcula próximo intervalo (com freio de erros e `is_requeue`), atualiza XP/combo/ofensiva e sincroniza no Vercel Blob. |
| `POST` | `/api/hesitate` | Reclassifica acerto recém-dado como *"Chutei / Fiquei na dúvida"* (`reps=0`, `is_blind_spot=1`, retorno em `+1 dia`) sem duplicar XP. |
| `POST` | `/api/sprint_finish` | Registra recorde e bônus de XP do Desafio 60 Segundos. |
| `POST` | `/api/settings` | Salva protocolo SRS, horários de alerta e preferências visuais do perfil ativo. |
| `POST` | `/api/switch_user` | Define perfil ativo (`evans` ou `carla`) e grava cookie `sniper_user` no dispositivo. |
| `GET/POST` | `/api/backup` | Exporta ou restaura snapshot JSON completo do perfil ativo (`profile`, `card_progress`, `unlocked_achievements`, `review_logs`). |
| `POST` | `/api/test_alert` | Dispara alerta de teste (Toast nativo no Windows local ou Web Notification online). |
| `POST` | `/api/sync_materiais` | Sincroniza novos PDFs colocados localmente na pasta `Materiais/`. |

---

## 5. Cuidados Operacionais Importantes

1. **`requirements.txt` sem UTF-8 BOM:** O parser Python da Vercel (`uv`) falha se `requirements.txt` iniciar com bytes BOM (`EF BB BF`). Sempre salvar em UTF-8 puro (sem BOM).
2. **Proteção SSO da Vercel desativada (`ssoProtection: null`):** Mantida desativada no projeto `prj_SWFEKFmx86ydlb7FZKDgt3aZ6eSS` para que a Carla acesse `https://jogo-revisao.vercel.app` direto sem conta na Vercel.
3. **Integridade dos Dados dos Usuários:** Nunca apagar prefixos `sniper-state/evans/` ou `sniper-state/carla/` no Vercel Blob store `sniper-lacunas-usuarios`, nem versionar arquivos `*.db` no Git.
