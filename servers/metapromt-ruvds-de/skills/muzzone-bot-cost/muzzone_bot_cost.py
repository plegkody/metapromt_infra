#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Muzzone bot cost report.

Computes the cost of the Muzzone (org 2) AI bot's TEXT processing on DeepSeek,
by week and by month, and the average cost per dialog.

Data sources (all times UTC):
  * Money (authoritative): LiteLLM SpendLogs on metapromt-ruvds-de, two databases:
        - litellm_db : history up to 2026-12-07 07:32
        - litellm_v2 : from 2026-12-07 07:45 onward (new proxy)
    DeepSeek text models  = custom_llm_provider='deepseek'.
    Embeddings            = model ILIKE '%embedding%' (separate measure).
    EXCLUDED from bot text cost: image recognition (openrouter/google/gemini*),
    transcription (whisper) and other non-DeepSeek LLMs.
  * Dialogs / activity: Langfuse (ClickHouse, project muzzone). Each chat turn is a
    trace whose session_id is `chat_<id>`; DeepSeek generations carry token usage.
  * Chat catalogue: platform Postgres (metapromt-age-prod), schema metapromt, org 2:
    chats (titles, messages_count, created_at).

Method
  - Total DeepSeek spend per period comes from LiteLLM (what the client is billed).
  - The share of DeepSeek usage that belongs to dialogs (chat_* traces) vs background
    jobs is taken from Langfuse token usage; cost is attributed accordingly.
  - Per-chat cost = dialog DeepSeek spend distributed across chats in proportion to each
    chat's DeepSeek token usage (weighted by DeepSeek input/output price ratio).
  - "Dialog" for cost-per-dialog = a chat with at least one DeepSeek call in the period
    (active dialog). New dialogs (created in period) are reported too.

Usage:
    python muzzone_bot_cost.py
    python muzzone_bot_cost.py --from 2026-10-01 --to 2026-12-09
    python muzzone_bot_cost.py --no-open
"""
import argparse
import base64
import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ----------------------------------------------------------------------------- config
RUV_HOST = "metapromt-ruvds-de"
PROD_HOST = "metapromt-prod"
TEAM_ID = "7578caed-5d35-4b2f-a863-0e225e93b8e5"   # metapromt_muzzone
ORG_ID = 2                                          # МузZone on prod portal
LF_PROJECT = "cmv2tysx7000hq007c8uv6n0o"            # muzzone Langfuse project

# DeepSeek relative price weights (input vs output) to distribute spend across chats.
# deepseek-v4-flash: in 0.28e-6, out 0.42e-6 per token -> ratio 2:3.
W_IN = 0.28
W_OUT = 0.42

# Currency: LiteLLM SpendLogs are in USD. Conversion rates (editable via CLI) are
# shown in the report for readability. Rates as of 2026-12-08 (open.er-api.com).
KZT_RATE = 459.49
RUB_RATE = 83.17
RATE_DATE = "08.12.2026"


# ----------------------------------------------------------------------------- ssh/db
def _ssh(host: str, cmd: str, timeout: int = 300) -> str:
    r = subprocess.run(["ssh", "-n", host, cmd], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    if r.returncode != 0:
        sys.stderr.write(f"[ssh:{host}] rc={r.returncode} {r.stderr[:400]}\n")
    return r.stdout


def _b64(s: str) -> str:
    return base64.b64encode(s.encode("utf-8")).decode("ascii")


def pg_prod(sql: str) -> str:
    cmd = (f"echo {_b64(sql)} | base64 -d | docker exec -i metapromt-age-prod "
           f"psql -U metapromt -d metapromt -t -A -F '|'")
    return _ssh(PROD_HOST, cmd)


def ch(sql: str) -> str:
    cmd = (f"echo {_b64(sql)} | base64 -d | docker exec -i mp-prod-langfuse-clickhouse-1 "
           f"clickhouse-client --format TSV")
    return _ssh(PROD_HOST, cmd)


def litellm(sql: str) -> str:
    """Run identical SQL against both LiteLLM DBs (old + v2) and concat results."""
    old = _ssh(RUV_HOST, f"echo {_b64(sql)} | base64 -d | PGPASSFILE=~/.pgpass "
                         f"psql -h 127.0.0.1 -U plegkody -d litellm_db -t -A -F '|'")
    v2 = _ssh(RUV_HOST, "echo " + _b64(sql) + " | base64 -d | "
                        "PGPASSWORD=$(cat /etc/litellm2/secrets/db_password) "
                        "psql -h 127.0.0.1 -U litellm_v2 -d litellm_v2 -t -A -F '|'")
    return old + "\n" + v2


def _parse_ts(s: str) -> datetime:
    s = s.strip()
    base = s[:19]
    frac = 0.0
    if len(s) > 20 and s[19] == ".":
        try:
            frac = float("0" + s[19:26])
        except ValueError:
            frac = 0.0
    return datetime.strptime(base, "%Y-%m-%d %H:%M:%S") + timedelta(seconds=frac)


def period_of(d: date, gran: str) -> str:
    if gran == "month":
        return f"{d.year}-{d.month:02d}"
    iso = d.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


# ----------------------------------------------------------------------------- fetch
def fetch_litellm(start: str, end: str):
    sql = (f"select \"startTime\", model, coalesce(custom_llm_provider,''), prompt_tokens, "
           f"completion_tokens, total_tokens, spend, call_type "
           f"from \"LiteLLM_SpendLogs\" where team_id='{TEAM_ID}' "
           f"and \"startTime\">='{start}' and \"startTime\"<'{end}'")
    rows = []
    for line in litellm(sql).splitlines():
        p = line.split("|")
        if len(p) < 8:
            continue
        try:
            ts = _parse_ts(p[0])
        except Exception:
            continue
        rows.append({
            "ts": ts, "model": p[1], "provider": p[2],
            "pin": int(p[3] or 0), "pout": int(p[4] or 0), "tok": int(p[5] or 0),
            "spend": float(p[6] or 0), "call_type": p[7],
        })
    return rows


def fetch_langfuse_daily(start: str, end: str):
    """Per (session_id, date) and per date: DeepSeek obs count, tok_in, tok_out."""
    sql = (f"select toString(o.start_time) st, coalesce(t.session_id,''), "
           f"o.usage_details['input'], o.usage_details['output'] "
           f"from default.observations o left join default.traces t on t.id=o.trace_id "
           f"where o.project_id='{LF_PROJECT}' and o.is_deleted=0 and o.type='GENERATION' "
           f"and o.provided_model_name like 'deepseek%' and length(o.usage_details)>0 "
           f"and o.start_time>='{start} 00:00:00' and o.start_time<'{end} 00:00:00'")
    per_chat = defaultdict(lambda: {"calls": 0, "tin": 0, "tout": 0})
    per_day_all = defaultdict(lambda: {"tin": 0, "tout": 0})
    for line in ch(sql).splitlines():
        p = line.split("\t")
        if len(p) < 4:
            continue
        try:
            d = _parse_ts(p[0]).date()
        except Exception:
            continue
        tin = int(p[2] or 0)
        tout = int(p[3] or 0)
        sid = p[1]
        per_day_all[d]["tin"] += tin
        per_day_all[d]["tout"] += tout
        if sid.startswith("chat_"):
            k = (sid, d)
            per_chat[k]["calls"] += 1
            per_chat[k]["tin"] += tin
            per_chat[k]["tout"] += tout
    return per_chat, per_day_all


def fetch_chats():
    sql = (f"select json_build_object('id',id,'title',coalesce(title,''),"
           f"'source',coalesce(source,''),'msgs',messages_count,"
           f"'created',to_char(created_at,'YYYY-MM-DD'),'kind',coalesce(kind,''),"
           f"'mode',coalesce(mode,'')) "
           f"from chats where org_id={ORG_ID}")
    chats = {}
    for line in pg_prod(sql).splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        chats[int(o["id"])] = {"title": o["title"], "source": o["source"],
                               "msgs": int(o["msgs"] or 0), "created": o["created"],
                               "kind": o["kind"], "mode": o["mode"]}
    return chats


# ----------------------------------------------------------------------------- compute
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="dfrom", default="2026-10-10")
    ap.add_argument("--to", dest="dto", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--output", default=None)
    ap.add_argument("--kzt-rate", type=float, default=KZT_RATE, help="KZT per 1 USD")
    ap.add_argument("--rub-rate", type=float, default=RUB_RATE, help="RUB per 1 USD")
    args = ap.parse_args()

    end = (datetime.strptime(args.dto, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    print(f"Fetching LiteLLM spend {args.dfrom}..{args.dto} ...")
    ll = fetch_litellm(args.dfrom, end)
    print(f"  {len(ll)} LiteLLM rows")
    print("Fetching Langfuse daily deepseek usage ...")
    per_chat, per_day_all = fetch_langfuse_daily(args.dfrom, args.dto)
    print(f"  {len(per_chat)} (chat,day) rows")
    print("Fetching platform chats ...")
    chats = fetch_chats()
    print(f"  {len(chats)} chats in org")

    ds = [r for r in ll if r["provider"] == "deepseek" or "deepseek" in (r["model"] or "").lower()]
    emb = [r for r in ll if "embedding" in (r["model"] or "").lower()]
    ds_ids = set(id(r) for r in ds)
    emb_ids = set(id(r) for r in emb)
    other = [r for r in ll if id(r) not in ds_ids and id(r) not in emb_ids]

    chat_tok_by_day = defaultdict(lambda: [0, 0])
    chat_tok_by_chat = defaultdict(lambda: [0, 0])
    calls_by_chat = defaultdict(int)
    for (sid, d), v in per_chat.items():
        cid = int(sid[5:])
        chat_tok_by_day[d][0] += v["tin"]; chat_tok_by_day[d][1] += v["tout"]
        chat_tok_by_chat[cid][0] += v["tin"]; chat_tok_by_chat[cid][1] += v["tout"]
        calls_by_chat[cid] += v["calls"]

    def w(tin, tout):
        return tin * W_IN + tout * W_OUT

    def build(gran):
        P = {}

        def cell(key):
            if key not in P:
                P[key] = {"ds_spend": 0.0, "ds_calls": 0, "ds_tin": 0, "ds_tout": 0,
                          "emb_spend": 0.0, "emb_calls": 0, "emb_tok": 0,
                          "all_tin": 0, "all_tout": 0, "chat_tin": 0, "chat_tout": 0,
                          "active_chats": set(), "new_chats": 0}
            return P[key]

        for r in ds:
            c = cell(period_of(r["ts"].date(), gran))
            c["ds_spend"] += r["spend"]; c["ds_calls"] += 1
            c["ds_tin"] += r["pin"]; c["ds_tout"] += r["pout"]
        for r in emb:
            c = cell(period_of(r["ts"].date(), gran))
            c["emb_spend"] += r["spend"]; c["emb_calls"] += 1; c["emb_tok"] += r["tok"]
        for d, v in per_day_all.items():
            c = cell(period_of(d, gran))
            c["all_tin"] += v["tin"]; c["all_tout"] += v["tout"]
        for d, (tin, tout) in chat_tok_by_day.items():
            c = cell(period_of(d, gran))
            c["chat_tin"] += tin; c["chat_tout"] += tout
        for (sid, d), v in per_chat.items():
            cell(period_of(d, gran))["active_chats"].add(int(sid[5:]))
        for cid, ch in chats.items():
            if ch["created"]:
                try:
                    cd = datetime.strptime(ch["created"], "%Y-%m-%d").date()
                except Exception:
                    continue
                key = period_of(cd, gran)
                if key in P:
                    P[key]["new_chats"] += 1
        for key, c in P.items():
            denom = w(c["all_tin"], c["all_tout"])
            if denom > 0:
                frac = w(c["chat_tin"], c["chat_tout"]) / denom
            else:
                frac = 1.0 if c["active_chats"] else 0.0
            frac = min(max(frac, 0.0), 1.0)
            c["chat_frac"] = frac
            c["n_active"] = len(c["active_chats"])
            c["chat_spend"] = (c["ds_spend"] * frac) if c["n_active"] else 0.0
            c["calls_per_chat"] = (c["ds_calls"] / c["n_active"]) if c["n_active"] else 0
            c["cost_per_chat"] = (c["chat_spend"] / c["n_active"]) if c["n_active"] else 0
        return P

    by_month = build("month")
    by_week = build("week")

    total_chat_spend = sum(c["chat_spend"] for c in by_month.values())
    weights = {cid: w(t[0], t[1]) for cid, t in chat_tok_by_chat.items()}
    wsum = sum(weights.values()) or 1.0
    per_chat_cost = {cid: total_chat_spend * weights.get(cid, 0) / wsum for cid in chats}

    chat_rows = []
    for cid, cst in per_chat_cost.items():
        if cid not in chats:
            continue
        tin, tout = chat_tok_by_chat.get(cid, [0, 0])
        chat_rows.append({
            "id": cid, "title": chats[cid]["title"] or f"chat_{cid}",
            "source": chats[cid]["source"], "msgs": chats[cid]["msgs"],
            "calls": calls_by_chat.get(cid, 0), "tin": tin, "tout": tout,
            "cost": per_chat_cost.get(cid, 0.0),
        })
    active_rows = [r for r in chat_rows if r["calls"] > 0]
    active_rows.sort(key=lambda r: r["cost"], reverse=True)
    CUSTOMER_SRC = {"retail_crm", "chat_widget"}
    cust_rows = [r for r in active_rows if r["source"] in CUSTOMER_SRC]
    if not cust_rows:
        cust_rows = active_rows

    # ---- Excel styling
    wb = openpyxl.Workbook()
    HF = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
    HFILL = PatternFill("solid", start_color="2F5496")
    TITLE = Font(name="Calibri", bold=True, size=14, color="2F5496")
    BOLD = Font(name="Calibri", bold=True)
    B = Border(Side(style="thin"), Side(style="thin"), Side(style="thin"), Side(style="thin"))
    USD = '#,##0.0000'
    INT = '#,##0'
    F2 = '#,##0.00'

    def hdr(ws, row, cols, widths=None):
        for i, h in enumerate(cols, 1):
            c = ws.cell(row=row, column=i, value=h)
            c.font = HF; c.fill = HFILL; c.border = B
            c.alignment = Alignment(horizontal="center", wrap_text=True)
        if widths:
            for i, wd in enumerate(widths, 1):
                ws.column_dimensions[get_column_letter(i)].width = wd

    # Sheet: Сводка
    ws = wb.active
    ws.title = "Сводка"
    ws["A1"] = "Стоимость AI-бота МузZone (DeepSeek, текстовые обработки)"
    ws["A1"].font = TITLE
    ws["A2"] = f"Период: {args.dfrom} — {args.dto}    Сформировано: {datetime.now():%d.%m.%Y %H:%M}"
    ws["A3"] = (f"Организация: МузZone (org {ORG_ID})   LiteLLM team: metapromt_muzzone   "
                f"Деньги: LiteLLM SpendLogs   Диалоги: Langfuse + платформа")
    ws["A4"] = (f"ВАЛЮТА: все суммы в долларах США (USD). Пересчёт для справки: "
                f"1 USD = {args.kzt_rate:.2f} ₸ = {args.rub_rate:.2f} ₽ (на {RATE_DATE}).")
    ws["A4"].font = BOLD
    meth = [
        "",
        "МЕТОДИКА",
        "• Стоимость = фактические расходы LiteLLM по ключу metapromt_muzzone на моделях DeepSeek (в USD).",
        "• Только текстовые LLM-обработки DeepSeek. Исключены: распознавание изображений (gemini), транскрибация (whisper), прочие модели.",
        "• Имбеддинги (text-embedding) показаны отдельно.",
        "• Диалог = чат, в котором была хотя бы одна обработка DeepSeek в периоде (активный чат).",
        "• Доля DeepSeek-расходов на диалоги (а не фоновые задачи) берётся из токенов Langfuse (трассы chat_*).",
        "• Стоимость чата распределена пропорционально его токенам DeepSeek (вход×0.28 + выход×0.42).",
    ]
    r = 6
    for line in meth:
        ws.cell(row=r, column=1, value=line).font = (BOLD if line == "МЕТОДИКА" else None)
        r += 1
    r0 = r + 1

    g_ds = sum(c["ds_spend"] for c in by_month.values())
    g_chat = sum(c["chat_spend"] for c in by_month.values())
    g_calls = sum(c["ds_calls"] for c in by_month.values())
    g_emb_sp = sum(c["emb_spend"] for c in by_month.values())
    g_emb_calls = sum(c["emb_calls"] for c in by_month.values())
    g_active = set()
    for c in by_month.values():
        g_active |= c["active_chats"]
    tot = [
        ("Всего израсходовано на DeepSeek (текст)", g_ds, USD),
        ("в т.ч. на диалоги (чаты)", g_chat, USD),
        ("в т.ч. фоновые задачи", g_ds - g_chat, USD),
        ("Обращений к DeepSeek (всего вызовов)", g_calls, INT),
        ("Активных диалогов", len(g_active), INT),
        ("Средняя цена диалога", (g_chat / len(g_active)) if g_active else 0, USD),
        ("Среднее число вызовов DeepSeek на диалог", (g_calls / len(g_active)) if g_active else 0, F2),
        ("Имбеддинги — стоимость", g_emb_sp, USD),
        ("Имбеддинги — вызовов", g_emb_calls, INT),
        ("ИТОГО DeepSeek + имбеддинги", g_ds + g_emb_sp, USD),
    ]
    # header row for totals (USD / KZT / RUB)
    ws.cell(row=r0, column=1, value="ИТОГО ЗА ПЕРИОД").font = TITLE
    for ci, h in [(2, "USD"), (3, "₸ (KZT)"), (4, "₽ (RUB)")]:
        cc = ws.cell(row=r0, column=ci, value=h)
        cc.font = HF; cc.fill = HFILL; cc.border = B
        cc.alignment = Alignment(horizontal="center")
    for i, (lab, val, fmt) in enumerate(tot, r0 + 1):
        ws.cell(row=i, column=1, value=lab).border = B
        c = ws.cell(row=i, column=2, value=round(val, 6) if isinstance(val, float) else val)
        c.number_format = fmt; c.border = B; c.font = BOLD
        if fmt == USD:
            for ci, rate in [(3, args.kzt_rate), (4, args.rub_rate)]:
                cc = ws.cell(row=i, column=ci, value=round(val * rate, 2))
                cc.number_format = F2; cc.border = B
    ws.column_dimensions["A"].width = 50
    ws.column_dimensions["B"].width = 16
    ws.column_dimensions["C"].width = 16
    ws.column_dimensions["D"].width = 16

    def period_sheet(title, P):
        s = wb.create_sheet(title)
        cols = ["Период", "Расход DeepSeek, USD", "Расход DeepSeek, ₸", "Доля на диалоги, USD",
                "Вызовов DeepSeek", "Активных диалогов", "Новых диалогов", "Вызовов на диалог",
                "Средняя цена диалога, USD", "Средняя цена диалога, ₸", "Имбеддинги, USD",
                "Имбеддинги, вызовов"]
        hdr(s, 1, cols, [12, 16, 16, 15, 12, 12, 11, 12, 16, 16, 13, 12])
        TGT = '#,##0'
        fmts = [None, USD, TGT, USD, INT, INT, INT, F2, USD, F2, USD, INT]
        kzt = args.kzt_rate
        rr = 2
        for key in sorted(P):
            c = P[key]
            vals = [key, round(c["ds_spend"], 6), round(c["ds_spend"] * kzt, 0),
                    round(c["chat_spend"], 6), c["ds_calls"], c["n_active"], c["new_chats"],
                    round(c["calls_per_chat"], 2), round(c["cost_per_chat"], 6),
                    round(c["cost_per_chat"] * kzt, 2), round(c["emb_spend"], 6), c["emb_calls"]]
            for i, (v, f) in enumerate(zip(vals, fmts), 1):
                cc = s.cell(row=rr, column=i, value=v); cc.border = B
                if f:
                    cc.number_format = f
            rr += 1
        # totals
        t_ds = sum(P[k]["ds_spend"] for k in P)
        t_chat = sum(P[k]["chat_spend"] for k in P)
        t_calls = sum(P[k]["ds_calls"] for k in P)
        t_active = sum(P[k]["n_active"] for k in P)
        t_new = sum(P[k]["new_chats"] for k in P)
        t_emb = sum(P[k]["emb_spend"] for k in P)
        t_embc = sum(P[k]["emb_calls"] for k in P)
        avg_cost = (g_chat / len(g_active)) if g_active else 0
        total_vals = ["ИТОГО", round(t_ds, 6), round(t_ds * kzt, 0), round(t_chat, 6),
                      t_calls, t_active, t_new, None, round(avg_cost, 6),
                      round(avg_cost * kzt, 2), round(t_emb, 6), t_embc]
        for i, (v, f) in enumerate(zip(total_vals, fmts), 1):
            if v is None:
                continue
            cc = s.cell(row=rr, column=i, value=v)
            cc.font = BOLD; cc.border = B
            if f:
                cc.number_format = f
        if cust_rows:
            costs = sorted(r["cost"] for r in cust_rows)
            n = len(costs)
            med = costs[n // 2] if n % 2 else (costs[n // 2 - 1] + costs[n // 2]) / 2
            rr += 2
            s.cell(row=rr, column=1, value="Распределение цены клиентского диалога (весь период)").font = BOLD
            for lab, v in [("мин", costs[0]), ("медиана", med),
                           ("среднее", sum(costs) / n), ("макс", costs[-1])]:
                rr += 1
                s.cell(row=rr, column=1, value=lab).border = B
                cc = s.cell(row=rr, column=2, value=round(v, 6)); cc.number_format = USD; cc.border = B
                cc = s.cell(row=rr, column=3, value=round(v * kzt, 2)); cc.number_format = F2; cc.border = B

    period_sheet("По месяцам", by_month)
    period_sheet("По неделям", by_week)

    # Sheet: По моделям
    s = wb.create_sheet("По моделям")
    model_month = defaultdict(lambda: {"calls": 0, "spend": 0.0, "tok": 0})
    for r in ll:
        key = (period_of(r["ts"].date(), "month"), r["model"] or r["provider"], r["provider"])
        model_month[key]["calls"] += 1
        model_month[key]["spend"] += r["spend"]
        model_month[key]["tok"] += r["tok"]
    hdr(s, 1, ["Месяц", "Модель", "Провайдер", "Вызовов", "Стоимость, USD", "Токенов"],
        [10, 34, 14, 12, 14, 16])
    rr = 2
    for (mon, model, prov) in sorted(model_month):
        d = model_month[(mon, model, prov)]
        for i, (v, f) in enumerate([(mon, None), (model, None), (prov, None),
                                    (d["calls"], INT), (round(d["spend"], 6), USD),
                                    (d["tok"], INT)], 1):
            cc = s.cell(row=rr, column=i, value=v); cc.border = B
            if f:
                cc.number_format = f
        rr += 1

    def chat_sheet(title, rows):
        s = wb.create_sheet(title)
        hdr(s, 1, ["chat_id", "Название", "Источник", "Сообщений", "Вызовов DeepSeek",
                   "Токенов (вх+вых)", "Стоимость, USD", "Стоимость, ₸"],
            [10, 40, 14, 12, 16, 16, 15, 14])
        rr = 2
        for r in rows:
            for i, (v, f) in enumerate([
                    (r["id"], INT), (r["title"][:60], None), (r["source"], None),
                    (r["msgs"], INT), (r["calls"], INT), (r["tin"] + r["tout"], INT),
                    (round(r["cost"], 6), USD), (round(r["cost"] * args.kzt_rate, 2), F2)], 1):
                cc = s.cell(row=rr, column=i, value=v); cc.border = B
                if f:
                    cc.number_format = f
            rr += 1

    chat_sheet("Топ-20 дорогих чатов", cust_rows[:20])
    chat_sheet("20 самых дешевых чатов", list(sorted(cust_rows, key=lambda r: r["cost"]))[:20])
    chat_sheet("Все активные чаты", active_rows)

    # Sheet: Имбеддинги
    s = wb.create_sheet("Имбеддинги")
    hdr(s, 1, ["Месяц", "Вызовов", "Токенов", "Стоимость, USD", "Стоимость, ₸"],
        [10, 12, 16, 15, 14])
    emb_month = defaultdict(lambda: {"calls": 0, "tok": 0, "spend": 0.0})
    for r in emb:
        k = period_of(r["ts"].date(), "month")
        emb_month[k]["calls"] += 1
        emb_month[k]["tok"] += r["tok"]
        emb_month[k]["spend"] += r["spend"]
    rr = 2
    for k in sorted(emb_month):
        d = emb_month[k]
        for i, (v, f) in enumerate([(k, None), (d["calls"], INT), (d["tok"], INT),
                                    (round(d["spend"], 6), USD),
                                    (round(d["spend"] * args.kzt_rate, 2), F2)], 1):
            cc = s.cell(row=rr, column=i, value=v); cc.border = B
            if f:
                cc.number_format = f
        rr += 1

    if args.output:
        out = args.output
    else:
        tmp = Path(os.environ.get("TEMP", "/tmp")) / "opencode"
        tmp.mkdir(parents=True, exist_ok=True)
        out = str(tmp / f"muzzone_bot_cost_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
    wb.save(out)
    print(f"\nSaved: {out}")

    print("\n=== ИТОГИ ПО МЕСЯЦАМ (в USD) ===")
    print(f"{'Месяц':<10}{'DeepSeek USD':>13}{'вызовов':>10}{'актив.диал.':>12}"
          f"{'$/диалог':>11}{'выз./диал':>10}{'эмбед USD':>11}")
    for k in sorted(by_month):
        c = by_month[k]
        print(f"{k:<10}{c['ds_spend']:>13.4f}{c['ds_calls']:>10}{c['n_active']:>12}"
              f"{c['cost_per_chat']:>11.4f}{c['calls_per_chat']:>10.1f}{c['emb_spend']:>11.4f}")
    avg = (g_chat / len(g_active)) if g_active else 0
    print(f"\nВсего DeepSeek: ${g_ds:.4f} (≈ {g_ds*args.kzt_rate:,.0f} ₸ / {g_ds*args.rub_rate:,.0f} ₽) | "
          f"на диалоги: ${g_chat:.4f} | активных диалогов: {len(g_active)} | "
          f"ср. цена диалога: ${avg:.4f} (≈ {avg*args.kzt_rate:.1f} ₸)")

    if not args.no_open:
        os.startfile(out)
        print("Opened in Excel.")


if __name__ == "__main__":
    main()
