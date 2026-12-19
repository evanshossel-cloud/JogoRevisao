# -*- coding: utf-8 -*-
"""
Sistema de Alertas Locais no Windows para o Sniper de Lacunas (Câmara dos Deputados)
- Dispara Notificação Toast nativa do Windows + som discreto + janela rápida clicável
- Agenda / atualiza tarefas diárias no Agendador de Tarefas do Windows (schtasks)
  para avisar nos horários configurados mesmo com o navegador e o servidor fechados.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Any, Dict, List

import engine

BASE_DIR = Path(__file__).resolve().parent
TASK_PREFIX = "SniperLacunasCamara_"
APP_URL = "http://127.0.0.1:8765"
LAUNCHER_BAT = BASE_DIR / "Iniciar_Jogo_Revisao.bat"


def build_alert_summary() -> Dict[str, Any]:
    engine.init_db()
    engine.load_json_cards_into_db()
    stats = engine.get_dashboard_stats()
    ricd = stats["subjects"]["ricd"]
    fala = stats["subjects"]["fala_ia"]
    lic = stats["subjects"].get("licitacoes")

    days = stats["days_remaining"]
    ricd_pend = max(0, ricd["due_today"])
    fala_pend = max(0, fala["due_today"])
    lic_pend = max(0, lic["due_today"]) if lic else 0
    ricd_rec = ricd["recommended_today"]
    fala_rec = fala["recommended_today"]
    lic_rec = lic["recommended_today"] if lic else 0
    rev_today = ricd["reviewed_today"] + fala["reviewed_today"] + (lic["reviewed_today"] if lic else 0)

    title = f"🎯 Sniper Câmara — Faltam {days} dias (17/01/27)"
    if ricd_pend + fala_pend + lic_pend > 0:
        body = (
            f"Revisões vencendo hoje: {ricd_pend} de RICD, {fala_pend} de Fala/IA e {lic_pend} de Licitações "
            f"(Meta do dia: {ricd_rec + fala_rec + lic_rec} tiros). Mantenha sua ofensiva de {stats['streak_days']}d!"
        )
    else:
        lic_unseen = min(15, lic["unseen_cards"]) if lic else 0
        body = (
            f"Fila vencida zerada hoje ({rev_today} tiros feitos)! "
            f"Avance +{min(15, ricd['unseen_cards'])} inéditos de RICD, +{min(15, fala['unseen_cards'])} de Fala/IA e +{lic_unseen} de Licitações."
        )

    return {
        "title": title,
        "body": body,
        "days_remaining": days,
        "ricd_due": ricd_pend,
        "fala_due": fala_pend,
        "licitacoes_due": lic_pend,
        "total_recommended": ricd_rec + fala_rec + lic_rec,
        "reviewed_today": rev_today,
    }


def show_windows_toast(title: str, body: str, interactive_popup: bool = False) -> bool:
    """
    Dispara Notificação Toast nativa do Windows 10/11 via WinRT PowerShell + som do sistema.
    Se interactive_popup=True (quando chamado pelo Agendador com app fechado), também
    oferece botão rápido para abrir o jogo imediatamente em 1 clique.
    """
    safe_title = title.replace("'", " ").replace('"', " ").replace("&", "e")
    safe_body = body.replace("'", " ").replace('"', " ").replace("&", "e")
    bat_str = str(LAUNCHER_BAT).replace("'", "''")

    ps_script = f"""
$ErrorActionPreference = 'SilentlyContinue'
[console]::beep(880, 140)
[console]::beep(1175, 180)

$xmlStr = @"
<toast activationType="protocol" launch="{APP_URL}">
  <visual>
    <binding template="ToastGeneric">
      <text>{safe_title}</text>
      <text>{safe_body}</text>
    </binding>
  </visual>
  <audio src="ms-winsoundevent:Notification.Reminder"/>
</toast>
"@

$shownToast = $false
try {{
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($xmlStr)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Windows PowerShell')
    $notifier.Show($toast)
    $shownToast = $true
}} catch {{
    $shownToast = $false
}}

if ({'$true' if interactive_popup else '$false'} -or (-not $shownToast)) {{
    Add-Type -AssemblyName PresentationFramework
    $res = [System.Windows.MessageBox]::Show(
        "{safe_body}`n`nDeseja abrir o Sniper de Lacunas agora para fazer sua revisão?",
        "{safe_title}",
        [System.Windows.MessageBoxButton]::YesNo,
        [System.Windows.MessageBoxImage]::Information
    )
    if ($res -eq [System.Windows.MessageBoxResult]::Yes) {{
        Start-Process -FilePath '{bat_str}'
    }}
}}
"""
    try:
        subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-WindowStyle",
                "Hidden",
                "-Command",
                ps_script,
            ],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return True
    except Exception as exc:
        print(f"[WARN] Falha ao exibir alerta Windows: {exc}")
        return False


def configure_scheduled_tasks(times: List[str], enabled: bool = True) -> Dict[str, Any]:
    """Configura tarefas diárias locais no Agendador de Tarefas do Windows (schtasks)."""
    # Remove tarefas anteriores com nosso prefixo (slots 1..5)
    for idx in range(1, 6):
        tname = f"{TASK_PREFIX}{idx}"
        subprocess.run(
            ["schtasks.exe", "/Delete", "/TN", tname, "/F"],
            capture_output=True,
            text=True,
            encoding="cp850",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    if not enabled or not times:
        return {"ok": True, "scheduled": [], "message": "Alertas automáticos do Windows desativados."}

    py_exe = sys.executable
    # Usa pythonw.exe se existir ao lado do python.exe para rodar sem piscar janela de console
    pyw = Path(py_exe).with_name("pythonw.exe")
    runner = str(pyw if pyw.exists() else py_exe)
    script_path = str(Path(__file__).resolve())

    scheduled: List[str] = []
    errors: List[str] = []

    valid_times = []
    for t in times[:5]:
        t = t.strip()
        if len(t) == 5 and t[2] == ":":
            valid_times.append(t)

    for idx, hhmm in enumerate(valid_times, start=1):
        tname = f"{TASK_PREFIX}{idx}"
        tr_cmd = f'"{runner}" "{script_path}" --scheduled-fire'
        proc = subprocess.run(
            [
                "schtasks.exe",
                "/Create",
                "/SC",
                "DAILY",
                "/TN",
                tname,
                "/TR",
                tr_cmd,
                "/ST",
                hhmm,
                "/F",
            ],
            capture_output=True,
            text=True,
            encoding="cp850",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode == 0:
            scheduled.append(hhmm)
        else:
            errors.append(f"{hhmm}: {proc.stderr.strip() or proc.stdout.strip()}")

    return {
        "ok": len(errors) == 0,
        "scheduled": scheduled,
        "errors": errors,
        "message": (
            f"Alertas agendados no Windows todos os dias às {', '.join(scheduled)}."
            if scheduled
            else "Não foi possível registrar tarefa no schtasks."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Alertas locais Sniper de Lacunas")
    parser.add_argument("--test", action="store_true", help="Dispara um alerta de teste imediato")
    parser.add_argument("--scheduled-fire", action="store_true", help="Disparo agendado pelo Windows")
    parser.add_argument("--install-defaults", action="store_true", help="Registra horários salvos no banco")
    args = parser.parse_args()

    if args.install_defaults:
        engine.init_db()
        stats = engine.get_dashboard_stats()
        res = configure_scheduled_tasks(stats["alert_times"], stats["alerts_enabled"])
        print(res["message"])
        return

    summary = build_alert_summary()
    if args.scheduled_fire:
        show_windows_toast(summary["title"], summary["body"], interactive_popup=True)
    else:
        show_windows_toast(summary["title"], summary["body"], interactive_popup=False)


if __name__ == "__main__":
    main()
