"""PE 15: grounded RAG prompt. Chunks carry id, title and date; quote first, then answer; exact not-found wording;
retrieved text goes in the user turn; the most recent document wins a conflict. Code checks the quotes."""
import html
import sys

from call import TEXT, ask, obj
from templates import render

NOT_FOUND = "Không tìm thấy trong tài liệu."
DOCS = [  # two made-up policy notes that disagree on purpose, and one unrelated note
    {"id": "D1", "title": "Quy trình triển khai", "date": "2026-03-10",
     "text": "Triển khai production vào chiều thứ Sáu. Người duyệt là trưởng nhóm."},
    {"id": "D2", "title": "Cập nhật quy trình triển khai", "date": "2026-11-02",
     "text": "Từ nay triển khai production vào sáng thứ Ba. Không triển khai vào thứ Sáu."},
    {"id": "D3", "title": "Sao lưu dữ liệu", "date": "2026-08-15", "text": "Dữ liệu được sao lưu mỗi đêm lúc 2 giờ."},
]
SCHEMA = obj(quotes={"type": "array", "items": obj(id=TEXT, quote=TEXT)}, answer=TEXT)
QUESTIONS = ["Triển khai production vào ngày nào?", "Dữ liệu được sao lưu lúc nào?", "Ai trực cuối tuần?"]


def build(question, docs):
    """Documents first, question last, all in the user turn."""
    system, system_log = render("rag_system", 1, not_found=NOT_FOUND)
    tail, _ = render("rag_user", 1, question=question)
    blocks = "\n".join(f'<document id="{d["id"]}" title="{html.escape(d["title"])}" date="{d["date"]}">\n'
                       f'{html.escape(d["text"], quote=False)}\n</document>' for d in docs)
    return system, f"<documents>\n{blocks}\n</documents>\n{tail}", system_log


def check(answer, docs):
    by_id = {d["id"]: d["text"] for d in docs}
    errors = [f"quote not in {q['id']}" for q in answer["quotes"]
              if not q["quote"].strip() or q["quote"] not in by_id.get(q["id"], "")]
    if not answer["quotes"] and answer["answer"].strip() != NOT_FOUND:
        errors.append("an answer without quotes must be the exact not-found sentence")
    return errors


def main():
    for question in QUESTIONS:
        system, prompt, logged = build(question, DOCS)
        answer, meta = ask(system, prompt, SCHEMA, "rag", extra=logged)
        print(f"Q: {question}\n   quotes: {[(q['id'], q['quote']) for q in answer['quotes']]}\n"
              f"   answer: {answer['answer']}\n   check: {check(answer, DOCS) or 'ok'}  "
              f"[{logged['template']}@v{logged['version']} {logged['hash']} trace {meta['trace']}]")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
