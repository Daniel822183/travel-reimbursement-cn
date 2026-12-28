"""Inspect selected PDFs and impose unchanged invoice pages on portrait A4 paper."""
import hashlib
import re
from pathlib import Path
from decimal import Decimal
import pymupdf as pdf


def hints(document):
    pages = ["".join(p.get_text().split()) for p in document]
    layout = ["".join(p.get_text(sort=True).split()) for p in document]
    text = "\n".join(pages + layout)
    ids = []
    for page, aligned in zip(pages, layout):
        marked = re.findall(r"发票号码[:：]?(\d{20}|\d{8})(?!\d)", page)
        if not marked:
            marked = re.findall(r"发票号码[:：]?(\d{20}|\d{8})(?!\d)", aligned)
        if not marked:
            marked = re.findall(r"(?<!\d)(2\d{19})(?!\d)", page)
            if len(set(marked)) != 1:
                marked = []
        for code in marked:
            if code not in ids:
                ids.append(code)
    # Only accept amounts next to clear labels. Never sum tax and discount rows.
    amounts = re.findall(r"(?:[（(]小写[）)]|票价)[:：]?[¥￥]?(-?\d{1,8}\.\d{2})(?!\d)", text)
    if not amounts and "铁路电子客票" in text:
        amounts = re.findall(r"[¥￥](-?\d{1,8}\.\d{2})(?!\d)", text)
    category = ""
    for kind, keys in [
        ("住宿费", ("住宿费", "住宿服务", "客房费")), ("燃油费", ("汽油", "柴油")),
        ("餐饮费", ("餐饮服务", "餐饮费")), ("市内交通", ("滴滴出行", "出租车", "网约车")),
        ("车船费", ("铁路电子客票", "机票", "航空运输", "长途汽车", "客运站", "乘车人")),
        ("邮电费", ("邮政服务", "邮电费"))]:
        if any(k in text for k in keys):
            category = kind
            break
    dates = re.findall(r"开票日期[:：]?(\d{4})年(\d{1,2})月(\d{1,2})日", text)
    amounts = sorted(set(amounts))
    return {"pages": len(pages), "number_candidates": ids,
            "amount_candidates": amounts, "category_hint": category,
            "date_hint": "%s-%02d-%02d" % (dates[0][0], int(dates[0][1]), int(dates[0][2])) if dates else "",
            "needs_visual_review": True, "no_text_pages": [i+1 for i, s in enumerate(pages) if not s]}


def scan_file(path):
    with pdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass:
            raise ValueError("请提供可打开的 PDF 文件")
        return {"file": path.name, **hints(doc)}


def build(folder, report, rows, attachments):
    from form import render
    cats = report["categories"]
    other = [k for k in ("餐饮费", "燃油费", "其他") if Decimal(cats[k])]
    def fee(k):
        return cats[k] if Decimal(cats[k]) else ""
    note = ("发票小计 {:,.2f} 元，出差津贴 {:,.2f} 元/天 × {} 天 = {:,.2f} 元。"
            .format(Decimal(report["subtotal"]), Decimal(report["rate"]), report["days"], Decimal(report["allowance"])))
    data = dict(report, name=report["traveler"], reason=report["purpose"],
                transport=fee("车船费"), hotel=fee("住宿费"), local=fee("市内交通"),
                postage=fee("邮电费"), other_label="\n".join(other),
                other=sum(Decimal(cats[k]) for k in other) or "",
                upper=report["uppercase"], note=note,
                demo=any(r["number"].upper().startswith("DEMO-") for r in rows))
    form = folder / "form.pdf"
    render(form, data)
    with pdf.open(form) as source:
        a4 = source[0].rect
        printed = "".join(source[0].get_text().split())
        if report["uppercase"] not in printed or printed.count(f'{Decimal(report["total"]):,.2f}') < 2:
            raise ValueError("PDF 金额自检失败，请改用离线网页核对")
        if attachments is None:
            return
        root = Path(attachments).resolve(strict=True)
        if not root.is_dir():
            raise ValueError("附件目录不存在")
        seen = set()
        index = [[1, "差旅费报销单", 1]]
        pages = 0
        with pdf.open() as packet:
            packet.insert_pdf(source)
            for i, row in enumerate(rows, 1):
                name = row.get("file", "").strip().replace(chr(92), "/")
                if not name or Path(name).is_absolute() or ".." in name.split("/") or re.match(r"^[a-zA-Z]:", name):
                    raise ValueError(f"第 {i} 张需要附件目录下的相对文件名")
                path = (root / name).resolve(strict=True)
                if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() != ".pdf":
                    raise ValueError(f"第 {i} 张附件未通过路径或 PDF 格式检查")
                raw = path.read_bytes()
                digest = hashlib.sha256(raw).digest()
                if digest in seen:
                    raise ValueError(f"第 {i} 张与前面的 PDF 内容相同")
                seen.add(digest)
                with pdf.open(stream=raw, filetype="pdf") as inv:
                    if inv.needs_pass or not inv.is_pdf or not len(inv):
                        raise ValueError(f"无法打开第 {i} 张附件")
                    h = hints(inv)
                    declared = "".join(row["number"].split())
                    numbers = h["number_candidates"]
                    if len(numbers) > 1 or (numbers and numbers[0] != declared):
                        raise ValueError(f"第 {i} 张 PDF 疑似含多张发票或票号与录入不同，请核对")
                    if not numbers:
                        report["warnings"].append(f"第 {i} 张 PDF 未提取到明确号码，需目视比对")
                    amounts = h["amount_candidates"]
                    if len(amounts) == 1 and Decimal(amounts[0]) != Decimal(str(row["amount"])):
                        raise ValueError(f"第 {i} 张 PDF 票面金额与录入金额不符")
                    if len(amounts) != 1:
                        report["warnings"].append(f"第 {i} 张 PDF 金额需目视比对")
                    index.append([1, f"附件 {i} · {row['category']}", 2 + pages // 2])
                    inv.bake(annots=True, widgets=False)
                    for page in inv:
                        if pages % 2 == 0:
                            sheet = packet.new_page(width=a4.width, height=a4.height)
                        top = (pages % 2) * a4.height / 2
                        box = pdf.Rect(14, top+12, a4.width-14, top+a4.height/2-12)
                        rotation = -90 if page.rect.height > page.rect.width else 0
                        sheet.show_pdf_page(box, inv, page.number, rotate=rotation)
                        pages += 1
            packet.set_toc(index)
            packet.save(folder / "packet.pdf", garbage=4, deflate=True)
        with pdf.open(folder / "packet.pdf") as out:
            if len(out) != 1 + (pages + 1)//2:
                raise ValueError("拼版页数不符")
        report.update(attachment_pages=pages, packet_sheets=1 + (pages + 1)//2)
