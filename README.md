# 🎯 Sniper de Lacunas — Câmara dos Deputados (`17/01/2027`)

Sistema rápido, objetivo e gamificado de **Revisão Espaçada** focado 100% nos PDFs da pasta `Materiais/` (**zero extrapolação externa**), dividido em três matérias independentes (**493 questões** no total):
1. **Regimento Interno da Câmara dos Deputados (RICD)** — `182` questões de lacuna validadas
2. **Reconhecimento de Fala, Transcrição e Inteligência Artificial** — `153` questões de lacuna validadas
3. **Licitação e Contratos (Lei nº 14.133/2021)** — `158` questões de lacuna validadas

---

## 🌐 Acesso Online (Produção Vercel — Homologado)
- **Link direto (PC e Celular):** https://jogo-revisao.vercel.app
- No primeiro acesso em cada aparelho, escolha o perfil (**👤 Evans** ou **👤 Carla**).
- Os dados de cada perfil ficam salvos separadamente na nuvem (**Vercel Blob Privado** em São Paulo `gru1`), e todo `git push` em `main` atualiza o site automaticamente sem mexer no progresso já estudado.

---

## 💻 Como Rodar Localmente no Windows (Opcional / Offline)
1. Dê **2 cliques** em `Iniciar_Jogo_Revisao.bat` (requer Python 3 instalado no Windows).
2. O jogo abrirá em `http://127.0.0.1:8765`.
3. Localmente, o progresso de cada pessoa fica salvo em `usuarios/evans.db` e `usuarios/carla.db` (ignorados pelo Git). Para puxar melhorias do GitHub sem tocar nos dados locais, use `Atualizar_Sistema.bat`.

---

## 📚 Documentação e Governança do Sistema
- [`HANDOFF.md`](HANDOFF.md) — Arquitetura híbrida completa (Vercel + Local), regras do motor SRS, banco de dados e endpoints.
- [`tasks.md`](tasks.md) — Checklist auditável de entregas concluídas, homologação em produção e backlog opcional.
- [`CHANGELOG.md`](CHANGELOG.md) — Histórico cronológico de versões.
- [`AGENT_CONTEXT.md`](AGENT_CONTEXT.md) — Guia rápido e restrições obrigatórias para futuros agentes de IA.
