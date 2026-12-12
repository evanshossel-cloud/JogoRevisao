# 🎯 Sniper de Lacunas — Câmara dos Deputados (17/01/2027)

Sistema local, rápido e gamificado de **Revisão Espaçada** focado 100% nos PDFs da pasta `Materiais/` (zero extrapolação externa), dividido em duas matérias independentes:
1. **Regimento Interno da Câmara dos Deputados (RICD)** — 182 questões de lacuna validadas
2. **Reconhecimento de Fala, Transcrição e Inteligência Artificial** — 153 questões de lacuna validadas

## Como Iniciar
1. Dê **2 cliques** em `Iniciar_Jogo_Revisao.bat` (requer Python 3 instalado no Windows).
2. O jogo abrirá em `http://127.0.0.1:8765`.
3. Escolha no canto superior direito o seu perfil (**👤 Evans** ou **👤 Carla**).

## Perfis Separados (Evans & Carla) e Atualizações Seguras
- O progresso de cada pessoa fica salvo isoladamente em `usuarios/evans.db` e `usuarios/carla.db` (ignorados pelo Git para nunca misturar ou sobrescrever estatísticas).
- Para atualizar o sistema em outro computador via GitHub sem tocar no progresso já estudado, basta clicar duas vezes em `Atualizar_Sistema.bat` (ou copiar os arquivos atualizados preservando a pasta `usuarios/`).
