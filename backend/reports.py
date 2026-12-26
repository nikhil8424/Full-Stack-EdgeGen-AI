import csv
import io
import json
import textwrap
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def json_report(data):
    return json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")


def csv_data(records):
    import pandas as pd
    return pd.json_normalize(records).to_csv(index=False).encode("utf-8-sig")


def pdf_report(run):
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    _, height = A4
    y = height-45
    def line(text):
        nonlocal y
        safe = str(text).encode("latin-1", "replace").decode("latin-1")
        for part in textwrap.wrap(safe, width=90, replace_whitespace=False) or [""]:
            if y < 45:
                pdf.showPage()
                y = height-45
            pdf.setFont("Helvetica", 10)
            pdf.drawString(40, y, part)
            y -= 15
    line("EdgeGen AI - Execution report")
    line(f"Status: {run.get('status')} | Completed: {run.get('completed', 0)}")
    for result in run.get("results", []):
        case = result["case"]
        line(f"{case['id']}  {'PASS' if result['passed'] else 'FAIL'}  {case['name']}")
        line(f"  {result['method']} {result['path']}  HTTP {result['status']}  {result['milliseconds']} ms")
        line(f"  Expected: {case['expected']} | Seed: {case.get('seed')} | Schema: {case.get('schema_version')}")
        if not result["passed"]:
            line("  " + result["reason"])
        line("  Request: " + json.dumps(case["payload"], ensure_ascii=True))
        line("  Response: " + json.dumps(result["response"], ensure_ascii=True))
        line("")
    pdf.save()
    return output.getvalue()
