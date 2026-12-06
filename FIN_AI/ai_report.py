"""Append clearly labelled AI advisory observations to existing Excel reports."""
from io import BytesIO
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

def append_ai_insights(report_bytes, module_name, analysis, anomalies):
    if not report_bytes:
        raise ValueError("The base reconciliation report is empty.")
    stream=BytesIO(report_bytes)
    wb=load_workbook(stream)
    name="AI Insights"
    if name in wb.sheetnames:
        del wb[name]
    ws=wb.create_sheet(name)
    ws.append(["FIN-AI | AI-GENERATED ADVISORY INSIGHTS"])
    ws.append(["Module",module_name])
    ws.append(["Important","These observations are advisory only. They do not alter matching, allocation, validation or accounting outcomes."])
    ws.append(["AI Summary",analysis.get("summary","")])
    ws.append([])
    ws.append(["Exception Reference","Priority","Explanation","Suggested Investigation","Evidence"])
    for item in analysis.get("observations",[]):
        ws.append([item.get("reference",""),item.get("priority","Review"),item.get("explanation",""),item.get("suggested_action",""),"; ".join(item.get("evidence",[]))])
    ws.append([])
    ws.append(["Statistical anomaly signals"])
    ws.append(["Source","Reference","Amount","Signal","Method","Review Note"])
    for item in (anomalies or []):
        ws.append([item.get("Source",""),item.get("Reference",""),item.get("Amount"),item.get("Signal",""),item.get("Method",""),item.get("Review Note","")])
    for cell in ws[1]:
        cell.font=Font(name="Poppins",size=11,bold=True,color="FFFFFF")
        cell.fill=PatternFill("solid",fgColor="17365D")
    for row in (6,):
        for cell in ws[row]:
            cell.font=Font(name="Poppins",size=9,bold=True,color="FFFFFF")
            cell.fill=PatternFill("solid",fgColor="17365D")
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            if cell.row not in (6,):
                cell.font=Font(name="Poppins",size=9,color="222222")
            cell.alignment=Alignment(vertical="top",wrap_text=True)
    for col,width in enumerate([24,14,65,60,55,65],start=1):
        ws.column_dimensions[get_column_letter(col)].width=width
    ws.freeze_panes="A7"
    ws.auto_filter.ref=f"A6:E{max(6,6+len(analysis.get('observations',[])))}"
    ws.sheet_view.showGridLines=False
    out=BytesIO(); wb.save(out); return out.getvalue()
