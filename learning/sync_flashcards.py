#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STM32 學習卡自動同步工具（sync_flashcards.py）
================================================
讀取同目錄下的：
  1. progress.json           （學習進度 App 產生的最新紀錄，唯讀不修改）
  2. flashcards_custom.json  （精選卡與自訂卡片庫）

合併產出：
  -> flashcards_data.js      （供 flashcards.html 離線載入）

行為說明：
  - 既有精選卡（flashcards_custom.json）完整保留，熟練度紀錄不受影響。
  - 未來在 progress.json 新增的任何筆記、問題、解法、面試卡（含既有課題或新開課題如 W02-S02、W02-S04...），
    只要其 entry id 不在 covered_entry_ids 中，就會自動轉成結構化學習卡加入卡組！
  - 可搭配參數：
      --include-all-notes   連同已涵蓋的舊筆記也全部自動轉卡
      --include-hal         一併納入舊版已封存 HAL 紀錄
"""

import argparse
import html
import json
import os
import re
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROGRESS_PATH = os.path.join(BASE_DIR, "progress.json")
CUSTOM_PATH = os.path.join(BASE_DIR, "flashcards_custom.json")
OUTPUT_JS_PATH = os.path.join(BASE_DIR, "flashcards_data.js")

TYPE_MAP = {
    "面試": "interview",
    "問題": "pitfall",
    "解法": "core",
    "筆記": "core",
}

TAG_KEYWORDS = [
    "RCC", "GPIO", "AFIO", "EXTI", "NVIC", "SCB", "SysTick", "FLASH",
    "TIM", "Timer", "PWM", "ARR", "PSC", "CCR", "USART", "UART", "CLI",
    "DMA", "I2C", "I²C", "SPI", "ADC", "IWDG", "WWDG", "RTC", "PWR",
    "HardFault", "CFSR", "HFSR", "Bootloader", "FreeRTOS", "RTOS",
    "volatile", "static", "const", "struct", "ABI", "AAPCS32",
    "BSRR", "ODR", "IDR", "CRL", "CRH", "AIRCR", "PRIGROUP", "PRIMASK",
    "PLL", "HSE", "HSI", "APB1", "APB2", "Wait State", "Linker", "Reset_Handler",
    "stack overflow", "tail-chaining", "weak", "timeout", "Ring Buffer",
]


def inline_md_to_html(text: str) -> str:
    """Convert inline markdown (`code`, **bold**) to safe HTML."""
    escaped = html.escape(text, quote=False)
    # Protect inline code first so ** inside code is untouched
    code_tokens = []

    def repl_code(m):
        idx = len(code_tokens)
        code_tokens.append(f"<code>{m.group(1)}</code>")
        return f"@@ICODE_{idx}@@"

    escaped = re.sub(r"`([^`]+)`", repl_code, escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"@@ICODE_(\d+)@@", lambda m: code_tokens[int(m.group(1))], escaped)
    return escaped


def markdown_to_html(md_text: str) -> str:
    """Lightweight Markdown -> HTML converter supporting code fences, tables, lists, blockquotes, headings."""
    lines = md_text.splitlines()
    out = []
    i = 0
    n = len(lines)

    def is_table_sep(line: str) -> bool:
        s = line.strip()
        return bool(s) and "|" in s and bool(re.match(r"^\|?[\s:\-|]+\|?$", s)) and "-" in s

    def split_table_row(line: str):
        s = line.strip()
        if s.startswith("|"):
            s = s[1:]
        if s.endswith("|"):
            s = s[:-1]
        # Handle escaped \| inside cells
        s = s.replace(r"\|", "@@PIPE@@")
        return [cell.replace("@@PIPE@@", "|").strip() for cell in s.split("|")]

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code_lines), quote=False)}</code></pre>")
            continue

        # Markdown table
        if "|" in stripped and i + 1 < n and is_table_sep(lines[i + 1]):
            headers = split_table_row(lines[i])
            i += 2
            rows = []
            while i < n and lines[i].strip() and "|" in lines[i]:
                rows.append(split_table_row(lines[i]))
                i += 1
            th_html = "".join(f"<th>{inline_md_to_html(h)}</th>" for h in headers)
            body_rows = []
            for r in rows:
                # Pad/trim to header width
                while len(r) < len(headers):
                    r.append("")
                tds = "".join(f"<td>{inline_md_to_html(c)}</td>" for c in r[: len(headers)])
                body_rows.append(f"<tr>{tds}</tr>")
            out.append(f"<table><thead><tr>{th_html}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>")
            continue

        # Blockquote
        if stripped.startswith(">"):
            q_lines = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(f"<blockquote>{'<br>'.join(inline_md_to_html(l) for l in q_lines)}</blockquote>")
            continue

        # Headings
        m_h = re.match(r"^#{1,4}\s+(.+)$", stripped)
        if m_h:
            out.append(f"<p><strong>{inline_md_to_html(m_h.group(1))}</strong></p>")
            i += 1
            continue

        # Unordered list
        if re.match(r"^[-*・•]\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*[-*・•]\s+", lines[i]):
                item_txt = re.sub(r"^\s*[-*・•]\s+", "", lines[i]).strip()
                items.append(f"<li>{inline_md_to_html(item_txt)}</li>")
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_txt = re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip()
                items.append(f"<li>{inline_md_to_html(item_txt)}</li>")
                i += 1
            out.append(f"<ol>{''.join(items)}</ol>")
            continue

        # Normal paragraph (collect contiguous plain lines)
        p_lines = []
        while i < n:
            cur = lines[i].strip()
            if (
                not cur
                or cur == "---"
                or cur.startswith("```")
                or cur.startswith(">")
                or re.match(r"^#{1,4}\s+", cur)
                or re.match(r"^[-*・•]\s+", cur)
                or re.match(r"^\d+\.\s+", cur)
                or ("|" in cur and i + 1 < n and is_table_sep(lines[i + 1]))
            ):
                break
            p_lines.append(cur)
            i += 1
        if p_lines:
            out.append(f"<p>{'<br>'.join(inline_md_to_html(l) for l in p_lines)}</p>")

    return "\n".join(out)


def extract_tags(task: dict, text: str, entry_type: str) -> list:
    tags = []
    topic = (task.get("topic") or "").strip()
    if topic:
        tags.append(topic)
    low = text.lower()
    for kw in TAG_KEYWORDS:
        if kw.lower() in low and kw not in tags:
            tags.append(kw)
        if len(tags) >= 5:
            break
    if entry_type == "面試" and "面試" not in tags:
        tags.append("面試")
    if not tags:
        tags.append(entry_type)
    return tags[:5]


def parse_entry_to_card(task: dict, entry: dict):
    """Convert a progress.json entry into a structured flashcard dict, or None if skipped."""
    etype = entry.get("type", "")
    if etype not in TYPE_MAP:
        return None

    raw = (entry.get("text") or "").strip()
    if len(raw) < 15:
        return None

    lines = raw.splitlines()
    # Find first non-empty line as title
    first_idx = next((idx for idx, l in enumerate(lines) if l.strip()), None)
    if first_idx is None:
        return None

    title_line = lines[first_idx].strip()
    rest_lines = lines[first_idx + 1 :]

    # Strip prefixes like 【筆記】, 【問題】, 【解法】, 【面試】, 標題：, **...**
    clean_title = re.sub(r"^【[^】]+】\s*", "", title_line)
    clean_title = re.sub(r"^標題[：:]\s*", "", clean_title)
    if clean_title.startswith("**") and clean_title.endswith("**") and len(clean_title) > 4:
        clean_title = clean_title[2:-2].strip()

    # Check if first non-empty line in rest is **TL;DR**
    tldr = ""
    body_start = 0
    for idx, l in enumerate(rest_lines):
        s = l.strip()
        if not s:
            continue
        if s.startswith("**") and s.endswith("**") and len(s) > 4 and not s.startswith("**1."):
            tldr = s[2:-2].strip()
            body_start = idx + 1
        else:
            body_start = idx
        break

    body_lines = rest_lines[body_start:]

    # Extract "可能的追問：..." if present
    followup = ""
    filtered_body_lines = []
    for l in body_lines:
        s = l.strip()
        if re.match(r"^可能的追問[：:]", s):
            followup = s
        else:
            filtered_body_lines.append(l)

    body_md = "\n".join(filtered_body_lines).strip()
    if not tldr:
        # Fallback TL;DR from first concise bullet or sentence
        first_line = next((l.strip().lstrip("-*・• ").strip() for l in filtered_body_lines if l.strip() and not l.strip().startswith("|") and not l.strip().startswith("```")), "")
        tldr = first_line[:140] if first_line else clean_title

    body_html = markdown_to_html(body_md) if body_md else f"<p>{inline_md_to_html(tldr)}</p>"

    # Frame question clearly based on entry type
    is_question = clean_title.endswith("？") or clean_title.endswith("?")
    card_type = TYPE_MAP[etype]
    if etype == "面試":
        front = f"【面試題】{clean_title}"
        hint = "先用一句話說出核心結論，再補上硬體原理、實測數據或比較表。"
    elif etype == "問題":
        front = f"【踩過的錯】{clean_title}" if is_question else f"【踩過的錯】{clean_title} — 錯在哪裡？正確觀念或修法是什麼？"
        hint = "回想當時踩坑的現象、根本原因，以及正確的寫法或排查步驟。"
    elif etype == "解法":
        front = f"【實作解法】{clean_title}" if is_question else f"【實作解法】{clean_title} — 為什麼這樣做？關鍵步驟與設定順序是什麼？"
        hint = "列出涉及的暫存器、設定順序與背後的硬體原因。"
    else:
        front = clean_title if is_question else f"{clean_title} — 核心原理與重點整理是什麼？"
        hint = "嘗試用自己的話口述核心機制與關鍵暫存器／條件。"

    if not followup:
        followup = f"自動同步自 {task['id']}（{entry.get('time', '')} · [{etype}]），原文可點擊右下角筆記連結查看。"

    task_id = task["id"]
    entry_id = entry.get("id") or f"idx{abs(hash(raw)) % 100000}"

    return {
        "id": f"AUTO-{entry_id}",
        "lesson": task_id,
        "type": card_type,
        "tags": extract_tags(task, raw, etype),
        "front": front,
        "hint": hint,
        "tldr": tldr,
        "body": body_html,
        "followup": followup,
        "source": f"notes/{task_id}.md",
        "origin": "auto",
        "entryId": entry_id,
        "createdAt": entry.get("time", ""),
    }


def make_lesson_meta(task: dict) -> dict:
    tid = task["id"]
    short = tid.replace("SPRINT-", "") if tid.startswith("SPRINT-") else tid
    return {
        "id": tid,
        "short": short,
        "title": task.get("title", tid),
        "stage": task.get("stage") or ("舊紀錄 (HAL)" if task.get("plan") != "SPRINT" else "其他"),
        "topic": task.get("topic") or "",
        "status": task.get("status") or "未開始",
        "order": task.get("order") if task.get("order") is not None else 999,
    }


def build_bundle(include_all_notes: bool = False, include_hal: bool = False) -> dict:
    with open(PROGRESS_PATH, encoding="utf-8") as f:
        prog = json.load(f)

    custom_cards = []
    covered_ids = set()
    if os.path.isfile(CUSTOM_PATH):
        with open(CUSTOM_PATH, encoding="utf-8") as f:
            custom_data = json.load(f)
        custom_cards = custom_data.get("cards", [])
        covered_ids = set(custom_data.get("covered_entry_ids", []))

    tasks = prog.get("tasks", [])
    selected_tasks = []
    for t in tasks:
        if t.get("plan") == "SPRINT":
            selected_tasks.append(t)
        elif include_hal:
            selected_tasks.append(t)

    selected_tasks.sort(key=lambda t: (t.get("order") if t.get("order") is not None else 999, t["id"]))

    # Find latest entry timestamp in progress.json
    latest_time = ""
    for t in selected_tasks:
        for e in t.get("entries", []):
            tm = e.get("time", "")
            if tm > latest_time:
                latest_time = tm

    # Convert uncovered (or all) entries into auto cards
    auto_cards = []
    existing_ids = {c["id"] for c in custom_cards}
    for t in selected_tasks:
        for e in t.get("entries", []):
            eid = e.get("id", "")
            if not include_all_notes and eid in covered_ids:
                continue
            card = parse_entry_to_card(t, e)
            if card and card["id"] not in existing_ids:
                auto_cards.append(card)
                existing_ids.add(card["id"])

    all_cards = []
    for c in custom_cards:
        item = dict(c)
        item.setdefault("origin", "curated")
        all_cards.append(item)
    all_cards.extend(auto_cards)

    # Build lesson lists
    card_lesson_ids = {c["lesson"] for c in all_cards}
    task_map = {t["id"]: make_lesson_meta(t) for t in selected_tasks}

    # Active lessons (have at least 1 card), ordered by progress.json order
    active_lessons = [
        task_map[t["id"]]
        for t in selected_tasks
        if t["id"] in card_lesson_ids
    ]
    # Add any custom-only lesson IDs not in progress.json
    known_active = {l["id"] for l in active_lessons}
    for cid in sorted(card_lesson_ids - known_active):
        active_lessons.append({
            "id": cid,
            "short": cid.replace("SPRINT-", ""),
            "title": cid,
            "stage": "自訂",
            "topic": "",
            "status": "自訂",
            "order": 9999,
        })

    # All selectable non-merged lessons (for the "Add Card" dropdown)
    all_lessons = [
        make_lesson_meta(t)
        for t in selected_tasks
        if not t.get("merged_into")
    ]

    # Sort cards by lesson order, keeping original order within each lesson
    lesson_order = {l["id"]: idx for idx, l in enumerate(active_lessons)}
    all_cards.sort(key=lambda c: lesson_order.get(c["lesson"], 9999))

    return {
        "version": 2,
        "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "progressLatestEntry": latest_time,
        "coveredEntryIds": sorted(covered_ids),
        "lessons": active_lessons,
        "allLessons": all_lessons,
        "cards": all_cards,
        "stats": {
            "total": len(all_cards),
            "curated": len(custom_cards),
            "auto": len(auto_cards),
            "lessons": len(active_lessons),
        },
    }


def write_bundle_js(bundle: dict, output_path: str = OUTPUT_JS_PATH):
    js_payload = json.dumps(bundle, ensure_ascii=False, indent=2).replace("</", "<\\/")
    content = (
        "// Auto-generated by sync_flashcards.py — DO NOT EDIT DIRECTLY.\n"
        "// Edit flashcards_custom.json or update progress.json, then run sync_flashcards.py.\n"
        f"window.FLASHCARDS_BUNDLE = {js_payload};\n"
    )
    with open(output_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def main():
    parser = argparse.ArgumentParser(description="同步 progress.json 與 flashcards_custom.json 產出 flashcards_data.js")
    parser.add_argument("--include-all-notes", action="store_true", help="連同已被精選卡涵蓋的舊筆記也全部自動轉卡")
    parser.add_argument("--include-hal", action="store_true", help="納入已封存的舊版 HAL 課題")
    args = parser.parse_args()

    if not os.path.isfile(PROGRESS_PATH):
        raise SystemExit(f"找不到 {PROGRESS_PATH}")

    bundle = build_bundle(
        include_all_notes=args.include_all_notes,
        include_hal=args.include_hal,
    )
    write_bundle_js(bundle)

    st = bundle["stats"]
    print("========================================")
    print("  STM32 學習卡同步完成！")
    print("========================================")
    print(f"  精選／自訂卡：{st['curated']} 張")
    print(f"  自動同步新卡：{st['auto']} 張")
    print(f"  總計學習卡　：{st['total']} 張（涵蓋 {st['lessons']} 個課題）")
    print(f"  輸出檔案　　：{OUTPUT_JS_PATH}")
    print("  請開啟或重新整理 flashcards.html 即可套用最新資料。")


if __name__ == "__main__":
    main()
