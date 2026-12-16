"""File audit primitives. Discovery never uploads or submits files."""
import io
import csv
from PIL import Image

async def discover_file_inputs(page):
    return await page.locator('input[type="file"]').evaluate_all("""els => els.slice(0,50).map((el,index) => ({
        index, accept: el.accept, multiple: el.multiple, disabled: el.disabled,
        label: el.getAttribute('aria-label') || [...(el.labels || [])].map(x=>x.innerText).join(' '),
        status: 'NOT_TESTED'
    }))""")

def synthetic_fixture(kind):
    """Return Playwright file payload containing only synthetic data."""
    if kind == "txt":
        return {"name":"audit-sample.txt","mimeType":"text/plain","buffer":b"Synthetic audit sample.\n"}
    if kind == "csv":
        out = io.StringIO()
        csv.writer(out).writerows([["id","value"],[1,"sample"],[2,"test"]])
        return {"name":"audit-sample.csv","mimeType":"text/csv","buffer":out.getvalue().encode("utf-8")}
    if kind in {"png","jpeg"}:
        out = io.BytesIO()
        Image.new("RGB",(64,64),(40,120,180)).save(out,format=kind.upper())
        return {"name":"audit-sample."+("jpg" if kind=="jpeg" else kind),
                "mimeType":"image/"+kind,"buffer":out.getvalue()}
    if kind == "pdf":
        out = io.BytesIO()
        Image.new("RGB", (128, 128), "white").save(out, format="PDF")
        return {"name":"audit-sample.pdf","mimeType":"application/pdf","buffer":out.getvalue()}
    if kind == "docx":
        from docx import Document
        out = io.BytesIO()
        document = Document()
        document.add_paragraph("Synthetic audit sample.")
        document.save(out)
        return {"name":"audit-sample.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":out.getvalue()}
    if kind == "xlsx":
        from openpyxl import Workbook
        out = io.BytesIO()
        workbook = Workbook()
        workbook.active.append(["id", "value"])
        workbook.active.append([1, "sample"])
        workbook.save(out)
        workbook.close()
        return {"name":"audit-sample.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":out.getvalue()}
    if kind == "wav":
        import wave
        out = io.BytesIO()
        with wave.open(out, "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(8000)
            audio.writeframes(b"\x00\x00" * 8000)
        return {"name":"audit-sample.wav","mimeType":"audio/wav","buffer":out.getvalue()}
    raise ValueError("Unsupported synthetic fixture type")
