"""One trip per record. Monetary calculations and the check command use only the standard library."""
import argparse
import json
import os
import re
import sys
import tempfile
import unicodedata
from datetime import date
from pathlib import Path

CATEGORIES = ("车船费", "住宿费", "市内交通", "邮电费", "餐饮费", "燃油费", "其他")
DIGITS = "零壹贰叁肆伍陆柒捌玖"
LIMIT = 10_000_000_000  # fen, exclusive


def upper(fen):
    """Financial Chinese for whole amounts through 99,999,999.99."""
    if type(fen) is not int or not 0 <= fen < LIMIT:
        raise ValueError("金额应在 0 至 99,999,999.99 元之间")

    def group(n):
        words = ""
        gap = False
        for scale, unit in ((1000, "仟"), (100, "佰"), (10, "拾"), (1, "")):
            digit, n = divmod(n, scale)
            if digit:
                words += ("零" if gap else "") + DIGITS[digit] + unit
                gap = False
            elif words:
                gap = True
        return words

    yuan, part = divmod(fen, 100)
    high, low = divmod(yuan, 10000)
    whole = group(high) + "万" if high else ""
    if high and 0 < low < 1000:
        whole += "零"
    whole = (whole + group(low) or "零") + "元"
    if not part:
        return whole + "整"
    j, f = divmod(part, 10)
    return whole + (DIGITS[j] + "角" if j else ("零" if yuan else "")) + (DIGITS[f] + "分" if f else "整")


def cents(value, label):
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", text):
        raise ValueError(f"{label}需为非负金额，最多两位小数，单位元，不加逗号")
    a, _, b = text.partition(".")
    return int(a) * 100 + int(b.ljust(2, "0"))


def money(n):
    return f"{n // 100}.{n % 100:02d}"


def text(row, field, required=False, maxlen=120):
    value = row.get(field, "")
    if not isinstance(value, str) or len(value.strip()) > maxlen or any(ord(c) < 32 for c in value.strip()):
        raise ValueError(f"{field} 需为不超过 {maxlen} 字的单行文本")
    if required and not value.strip():
        raise ValueError(f"请填写 {field}")
    return value.strip()


def day(raw, label):
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
            return date.fromisoformat(raw)
    except ValueError:
        pass
    raise ValueError(f"{label} 需为真实日期 YYYY-MM-DD")


def identity(value):
    return "".join(unicodedata.normalize("NFKC", value).upper().split())


def check(data):
    if not isinstance(data, dict):
        raise ValueError("一次处理一个人的一次行程，请传入 JSON 对象")
    meta = {k: text(data, k, k == "traveler") for k in ("traveler", "department", "position", "purpose", "route")}
    if set(data) - set(meta) - {"start", "end", "issued", "rate", "invoices"}:
        raise ValueError("行程含未定义字段，请对照字段说明，不要额外传入核算结果")
    start = day(text(data, "start", True), "start")
    end = day(text(data, "end", True), "end")
    issued = day(text(data, "issued") or date.today().isoformat(), "issued")
    days = (end - start).days + 1
    if days < 1:
        raise ValueError("结束日期不能早于开始日期")
    rate = cents(data.get("rate"), "每日津贴 rate")
    rows = data.get("invoices")
    if not isinstance(rows, list) or not rows:
        raise ValueError("请提供至少一张确认计入的发票")
    totals = dict.fromkeys(CATEGORIES, 0)
    seen, files = set(), set()
    notes = ["填单日期早于返回日期，请核对"] if issued < end else []
    nights, missing = 0, False
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"第 {index} 项不是发票对象")
        if set(row) - {"number", "category", "date", "amount", "nights", "note", "file"}:
            raise ValueError(f"第 {index} 张含未定义字段，请仅传入确认计入的发票")
        number = identity(text(row, "number", True))
        if number in seen:
            raise ValueError(f"第 {index} 张票号重复，请合并同票多页，核对后再生成")
        seen.add(number)
        file = text(row, "file", maxlen=512)
        if file:
            standardized = file.replace(chr(92), "/")
            if standardized.startswith("/") or ".." in standardized.split("/") or re.match(r"^[A-Za-z]:", standardized):
                raise ValueError(f"第 {index} 张请使用附件目录内的相对路径")
            key = os.path.normpath(standardized).casefold()
            if key in files:
                raise ValueError(f"第 {index} 张附件重复")
            files.add(key)
        text(row, "note", maxlen=500)
        cat = text(row, "category", True)
        if cat not in totals:
            raise ValueError(f"第 {index} 张类别不支持，请按字段说明分类")
        fee = cents(row.get("amount"), f"第 {index} 张价税合计")
        if not fee:
            raise ValueError(f"第 {index} 张金额为零，请核对是否为附页或冲销")
        totals[cat] += fee
        if text(row, "date"):
            d = day(text(row, "date"), f"第 {index} 张开票日")
            if not start <= d <= end:
                notes.append(f"第 {index} 张开票日 {d.isoformat()} 在行程外，已计入，请核对归属")
        if cat == "住宿费":
            n = row.get("nights")
            if n in (None, ""):
                missing = True
            elif type(n) is int and 0 < n <= 99999:
                nights += n
            else:
                raise ValueError(f"第 {index} 张住宿天数需为正整数，无法确认时留空")
    if missing:
        notes.append("部分住宿天数缺失，表中住宿天数留空")
    if nights > days:
        notes.append("票列住宿天数超过出差天数，请复核")
    subtotal = sum(totals.values())
    allowance = days * rate
    total = subtotal + allowance
    return {**meta, "start": start.isoformat(), "end": end.isoformat(),
            "issued": issued.isoformat(), "days": days, "rate": money(rate),
            "count": len(rows), "nights": None if missing or not nights else nights,
            "categories": {key: money(fee) for key, fee in totals.items()},
            "subtotal": money(subtotal), "allowance": money(allowance),
            "total": money(total), "uppercase": upper(total), "warnings": notes}


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON 字段重复 {key}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description="差旅报销核算与打印文件生成，不发送打印任务")
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("check", help="核算并输出 JSON").add_argument("input", type=Path)
    scan = sub.add_parser("scan", help="读取指定 PDF 的候选字段，需核对")
    scan.add_argument("pdf", nargs="+", type=Path)
    builder = sub.add_parser("build", help="生成 PDF 和汇总")
    builder.add_argument("input", type=Path)
    builder.add_argument("--out", type=Path, required=True, help="新建输出目录")
    builder.add_argument("--attachments", type=Path, help="原始票据所在目录，指定后逐票核对并合并")
    args = parser.parse_args()
    if args.mode == "scan":
        from documents import scan_file
        results = [scan_file(p) for p in args.pdf]
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return
    data = json.loads(args.input.read_text(encoding="utf-8-sig"), parse_float=str, object_pairs_hook=unique_pairs)
    report = check(data)
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.mode == "build":
        from documents import build
        if args.out.exists():
            raise ValueError("输出目录已存在，请选用新目录以保留旧版本")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
            target = Path(tmp) / "files"
            target.mkdir()
            build(target, report, data["invoices"], args.attachments)
            (target / "summary.json").write_text(payload + "\n", encoding="utf-8")
            target.rename(args.out)
    print(payload)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except ImportError as exc:
        sys.exit(f"需要 PDF 依赖，请按说明安装 requirements.txt。{exc}")
    except (ValueError, OSError, RuntimeError) as exc:
        sys.exit(f"未生成文件。{exc}")
