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
    if kind in {"mp3", "mp4"}:
        import shutil
        import subprocess
        import tempfile
        from pathlib import Path
        executable = shutil.which("ffmpeg")
        if not executable:
            raise RuntimeError("FFmpeg unavailable; media fixture not generated")
        with tempfile.TemporaryDirectory(prefix="audit-fixture-") as folder:
            target = Path(folder) / ("audit-sample." + kind)
            args = (["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-c:a", "libmp3lame"]
                    if kind == "mp3" else
                    ["-f", "lavfi", "-i", "color=c=blue:s=64x64:r=10", "-c:v", "libx264", "-pix_fmt", "yuv420p"])
            subprocess.run([executable, "-nostdin", "-v", "error", *args, "-t", "1", str(target)],
                           check=True, timeout=15, capture_output=True)
            if not 0 < target.stat().st_size <= 1024 * 1024:
                raise ValueError("Media fixture size outside permitted bounds")
            return {"name":target.name,"mimeType":"audio/mpeg" if kind=="mp3" else "video/mp4",
                    "buffer":target.read_bytes()}
    raise ValueError("Unsupported synthetic fixture type")


def select_fixture(accept):
    """Select only a supported synthetic format; never guess unsupported formats."""
    formats = {
        "png": (".png", "image/png"), "jpeg": (".jpg", ".jpeg", "image/jpeg"),
        "csv": (".csv", "text/csv"), "txt": (".txt", "text/plain"),
        "pdf": (".pdf", "application/pdf"),
        "docx": (".docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        "xlsx": (".xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        "wav": (".wav", "audio/wav", "audio/x-wav"),
        "mp3": (".mp3", "audio/mpeg"), "mp4": (".mp4", "video/mp4"),
    }
    tokens = {token.strip().lower() for token in (accept or "").split(",") if token.strip()}
    if not tokens or "*/*" in tokens:
        return "txt"
    for kind, aliases in formats.items():
        if any(alias in tokens or ("/" in alias and alias.split("/")[0] + "/*" in tokens)
               for alias in aliases):
            return kind
    return None
