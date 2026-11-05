"""Export the Claude Code session transcript (JSONL) to a readable, shareable Markdown file.

Keeps: user messages (including pasted prompts) and assistant text replies, in order, with timestamps; each tool call
as one short line. Drops: hidden reasoning, tool outputs, system reminders, API/request metadata, account ids.
Redacts: e-mail addresses, Vietnamese phone numbers and the Windows user name.
    python export_chat.py SESSION.jsonl OUT.md
"""
import json
import re
import sys
from pathlib import Path

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)(?:\+?84|0)\d{9}(?!\d)")
USER = re.compile(r"(?i)(C:[\\/]+Users[\\/]+)Dawn")
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
PASTE = re.compile(r"</?pasted_content[^>]*>")
KEEP_EMAILS = {"ducsenpai000@gmail.com"}  # public commit e-mail of the GitHub account (already public in the repo)


def clean(text):
    text = REMINDER.sub("", text)
    text = PASTE.sub("", text)
    text = EMAIL.sub(lambda m: m.group(0) if m.group(0) in KEEP_EMAILS else "[email đã ẩn]", text)
    text = PHONE.sub("[số điện thoại đã ẩn]", text)
    text = USER.sub(r"\1<user>", text)
    return text.strip()


def tool_line(part):
    inp = part.get("input") or {}
    desc = inp.get("description") or inp.get("prompt") or inp.get("file_path") or inp.get("pattern") or \
        inp.get("query") or inp.get("skill") or inp.get("url") or ""
    desc = clean(str(desc)).replace("\n", " ")
    return f"- *[công cụ: {part.get('name')}]* {desc[:160]}"


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    lines = ["# Nhật ký trao đổi với Claude Code — dự án wildfire_research", "",
             "Xuất tự động từ phiên làm việc (11/10/2026 → nay). Đã bỏ: suy luận ẩn, kết quả công cụ, nhắc nhở hệ thống,",
             "siêu dữ liệu API. Đã ẩn: e-mail, số điện thoại, tên người dùng Windows. Mỗi lần gọi công cụ chỉ ghi một dòng.",
             "Phần trước khi hội thoại được nén (21/10) vẫn đầy đủ vì file nhật ký giữ toàn bộ lịch sử.", ""]
    last_role = None
    n_user = n_asst = 0
    for raw in src.open(encoding="utf-8"):
        try:
            r = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if r.get("type") not in ("user", "assistant") or r.get("isSidechain"):
            continue
        msg = r.get("message") or {}
        content = msg.get("content")
        parts = [{"type": "text", "text": content}] if isinstance(content, str) else (content or [])
        ts = (r.get("timestamp") or "")[:16].replace("T", " ")
        for part in parts:
            kind = part.get("type")
            if r["type"] == "user":
                if kind != "text" or r.get("isMeta"):
                    continue
                text = clean(part.get("text", ""))
                if not text or text.startswith("[Request interrupted") or "This session is being continued" in text:
                    continue
                lines += ["", "---", "", f"## 🧑 Người dùng — {ts} (UTC)", "", text]
                last_role = "user"
                n_user += 1
            elif kind == "text":
                text = clean(part.get("text", ""))
                if not text:
                    continue
                if last_role != "assistant":
                    lines += ["", f"### 🤖 Claude — {ts} (UTC)", ""]
                lines += [text, ""]
                last_role = "assistant"
                n_asst += 1
            elif kind == "tool_use":
                if last_role != "assistant":
                    lines += ["", f"### 🤖 Claude — {ts} (UTC)", ""]
                    last_role = "assistant"
                lines.append(tool_line(part))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{out}: {n_user} user messages, {n_asst} assistant text blocks, {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
