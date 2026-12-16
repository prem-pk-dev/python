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


async def upload_sample(page, selector, *, authorized=False, expected_origin=None):
    """Explicitly authorized single-input test; selecting a file can trigger a network upload."""
    from urllib.parse import urlsplit
    def origin(url):
        p = urlsplit(url)
        return (p.scheme, p.hostname, p.port or (443 if p.scheme == "https" else 80))
    if not authorized or not expected_origin:
        return {"status":"BLOCKED","reason":"Explicit upload authorization and origin required"}
    if origin(page.url) != origin(expected_origin):
        return {"status":"BLOCKED","reason":"Unexpected page origin"}
    try:
        control = page.locator(selector)
        if await control.count() != 1:
            return {"status":"NOT_TESTED","reason":"Selector must identify exactly one input"}
        info = await control.evaluate("""el => ({file:el.matches('input[type=file]'),
            disabled:el.disabled, accept:el.accept})""")
        if not info["file"] or info["disabled"]:
            return {"status":"BLOCKED","reason":"Not an enabled file input"}
        kind = select_fixture(info["accept"])
        if kind is None:
            return {"status":"NOT_TESTED","reason":"No compatible synthetic fixture"}
        fixture = synthetic_fixture(kind)
        if len(fixture["buffer"]) > 1024*1024:
            return {"status":"BLOCKED","reason":"Fixture exceeds size limit"}
        if origin(page.url) != origin(expected_origin):
            return {"status":"BLOCKED","reason":"Page origin changed"}
        await control.set_input_files(fixture, timeout=5000)
        selected = await control.evaluate("""el => [...el.files].map(f => ({name:f.name,size:f.size}))""")
        matched = any(f["name"] == fixture["name"] and f["size"] == len(fixture["buffer"]) for f in selected)
        return {"status":"PASS" if matched else "NOT_TESTED",
                "scope":"local file selection only", "fixture":fixture["name"],
                "bytes":len(fixture["buffer"]), "processing_status":"NOT_TESTED",
                "reason":"File selection observed" if matched else "Input may have been reset by application"}
    except Exception as exc:
        return {"status":"BLOCKED","reason":str(exc)[:200],"processing_status":"NOT_TESTED"}


async def observe_processing(page, *, success_selector, error_selector=None,
                             busy_selector=None, timeout_ms=30000, baseline_success=False):
    """Observe explicit application signals; never infer output validity from UI."""
    import asyncio
    import time
    if not success_selector or baseline_success:
        return {"status":"NOT_TESTED","reason":"Fresh success signal required"}
    timeout_ms = max(1000, min(int(timeout_ms), 60000))
    started = time.monotonic()
    busy_seen = False
    try:
        while (time.monotonic()-started)*1000 < timeout_ms:
            if error_selector and await page.locator(error_selector).first.is_visible():
                return {"status":"FAIL","reason":"Configured error signal visible",
                        "busy_observed":busy_seen}
            if busy_selector and await page.locator(busy_selector).first.is_visible():
                busy_seen = True
            elif await page.locator(success_selector).first.is_visible():
                return {"status":"PASS","scope":"configured UI completion signal only",
                        "busy_observed":busy_seen,"output_integrity":"NOT_TESTED",
                        "elapsed_ms":round((time.monotonic()-started)*1000)}
            await asyncio.sleep(0.25)
        return {"status":"NOT_TESTED","reason":"Completion not observed within timeout",
                "busy_observed":busy_seen,"output_integrity":"NOT_TESTED"}
    except Exception as exc:
        return {"status":"BLOCKED","reason":str(exc)[:200]}


async def processing_baseline(page, success_selector):
    """Call before selecting a file to reject pre-existing completion signals."""
    if not success_selector:
        return True
    return await page.locator(success_selector).first.is_visible()


async def verify_download(page, selector, *, authorized=False, expected_origin=None, expected_format=None, expected_dimensions=None, expected_content=None):
    """Verify an explicitly configured download, without opening or executing it."""
    import hashlib
    from urllib.parse import urlsplit
    def origin(url):
        p = urlsplit(url)
        return (p.scheme, p.hostname, p.port or (443 if p.scheme == "https" else 80))
    if not authorized or not expected_origin or origin(page.url) != origin(expected_origin):
        return {"status":"BLOCKED","reason":"Download authorization and matching origin required"}
    download = None
    try:
        control = page.locator(selector)
        if await control.count() != 1 or not await control.is_visible():
            return {"status":"NOT_TESTED","reason":"Unique visible download control required"}
        await control.click(trial=True, timeout=5000)
        if origin(page.url) != origin(expected_origin):
            return {"status":"BLOCKED","reason":"Page origin changed"}
        async with page.expect_download(timeout=15000) as event:
            await control.click(timeout=5000)
        download = await event.value
        import asyncio
        path = await asyncio.wait_for(download.path(), timeout=30)
        size = path.stat().st_size
        if not 0 < size <= 20 * 1024 * 1024:
            return {"status":"FAIL" if size == 0 else "BLOCKED",
                    "reason":"Empty file or inspection size limit exceeded","bytes":size}
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(65536), b""):
                digest.update(chunk)
        return {"status":"PASS","scope":"download completed and nonempty",
                "filename":download.suggested_filename,"bytes":size,
                "sha256":digest.hexdigest(),"format_integrity":inspect_output(path, expected_format, expected_dimensions),
                "content_correctness":compare_output(path, expected_content)}
    except Exception as exc:
        return {"status":"NOT_TESTED","reason":str(exc)[:200]}
    finally:
        if download is not None:
            try:
                import asyncio
                await asyncio.wait_for(download.cancel(), timeout=5)
                await asyncio.wait_for(download.delete(), timeout=5)
            except Exception:
                pass


def inspect_output(path, expected_format=None, expected_dimensions=None):
    """Bounded structural checks; never execute downloaded content."""
    import warnings
    if not expected_format:
        return {"status":"NOT_TESTED","reason":"Expected format not configured"}
    kind = expected_format.lower().lstrip(".")
    if kind == "jpg":
        kind = "jpeg"
    if kind in {"pdf","docx","xlsx","mp3","mp4"}:
        return inspect_complex_output(path, kind)
    if kind not in {"png","jpeg","webp","wav","txt","csv"}:
        return {"status":"NOT_TESTED","reason":"No structural validator for requested format"}
    try:
        if not 0 < path.stat().st_size <= 20*1024*1024:
            return {"status":"BLOCKED","reason":"Inspection size limit"}
        if kind in {"png","jpeg","webp"}:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path) as image:
                    actual = image.format.lower()
                    dimensions = list(image.size)
                    if actual != kind:
                        return {"status":"FAIL","reason":"Format mismatch","actual":actual}
                    if image.width*image.height > 16000000:
                        return {"status":"BLOCKED","reason":"Decoded pixel limit"}
                    image.verify()
                with Image.open(path) as image:
                    image.load()
            if expected_dimensions is not None and dimensions != list(expected_dimensions):
                return {"status":"FAIL","reason":"Dimension mismatch","actual_dimensions":dimensions}
            return {"status":"PASS","format":actual,"dimensions":dimensions,"scope":"image decoding"}
        if kind == "wav":
            import wave
            with wave.open(str(path),"rb") as audio:
                frames = audio.getnframes()
                expected = frames*audio.getnchannels()*audio.getsampwidth()
                if not 0 < expected <= 20*1024*1024:
                    return {"status":"BLOCKED","reason":"Decoded audio size limit"}
                if len(audio.readframes(frames)) != expected:
                    return {"status":"FAIL","reason":"Truncated PCM data"}
                return {"status":"PASS","scope":"PCM WAV structure","duration_seconds":frames/audio.getframerate()}
        with path.open("r",encoding="utf-8-sig",newline="") as stream:
            if kind == "csv":
                rows = 0
                for row in csv.reader(stream,strict=True):
                    rows += 1
                return {"status":"PASS" if rows else "FAIL","scope":"CSV parsing only","rows":rows}
            value = stream.read()
            return {"status":"PASS" if value and "\x00" not in value else "FAIL","scope":"UTF-8 text decoding"}
    except Exception as exc:
        return {"status":"FAIL","reason":str(exc)[:200]}


def inspect_complex_output(path, kind):
    import zipfile
    import shutil
    import subprocess
    import json
    try:
        if not 0 < path.stat().st_size <= 20*1024*1024:
            return {"status":"BLOCKED","reason":"Inspection size limit"}
        if kind in {"docx","xlsx"}:
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                if len(entries)>2000 or sum(e.file_size for e in entries)>50*1024*1024:
                    return {"status":"BLOCKED","reason":"Archive expansion limit"}
                names = {e.filename for e in entries}
                required = {"[Content_Types].xml", "_rels/.rels",
                            "word/document.xml" if kind=="docx" else "xl/workbook.xml"}
                if not required <= names or archive.testzip() is not None:
                    return {"status":"FAIL","reason":"Missing package parts or invalid CRC"}
                return {"status":"PASS","scope":"Office ZIP package structure and CRC only"}
        if kind == "pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path), strict=True)
            if reader.is_encrypted:
                return {"status":"NOT_TESTED","reason":"Encrypted PDF"}
            count = len(reader.pages)
            return {"status":"PASS" if count else "FAIL","pages":count,
                    "scope":"PDF page tree parsing only"}
        executable = shutil.which("ffprobe")
        if not executable:
            return {"status":"NOT_TESTED","reason":"FFprobe unavailable"}
        result = subprocess.run([executable,"-v","error","-protocol_whitelist","file",
                                 "-show_format","-show_streams","-of","json",str(path)],
                                capture_output=True,timeout=15,check=True)
        data = json.loads(result.stdout)
        formats = data.get("format",{}).get("format_name","").split(",")
        streams = data.get("streams",[])
        wanted = "audio" if kind=="mp3" else "video"
        matched = kind in formats and any(s.get("codec_type")==wanted for s in streams)
        return {"status":"PASS" if matched else "FAIL","scope":"Container and stream metadata only",
                "formats":formats,"stream_count":len(streams)}
    except ImportError:
        return {"status":"NOT_TESTED","reason":"Optional parser unavailable"}
    except subprocess.TimeoutExpired:
        return {"status":"BLOCKED","reason":"Media probe timeout"}
    except Exception as exc:
        return {"status":"FAIL","reason":str(exc)[:200]}


def compare_output(path, expected):
    """Compare explicitly supplied expectations, not guessed business requirements."""
    if expected is None:
        return {"status":"NOT_TESTED","reason":"No content expectation configured"}
    try:
        if not isinstance(expected, dict) or not 0 < path.stat().st_size <= 20*1024*1024:
            return {"status":"BLOCKED","reason":"Invalid expectation or file size"}
        kind = expected.get("kind")
        if kind == "text_exact":
            actual = path.read_text(encoding="utf-8-sig")
            matched = actual == expected["text"]
        elif kind == "csv_rows":
            with path.open("r",encoding="utf-8-sig",newline="") as stream:
                actual = list(csv.reader(stream,strict=True))
            matched = actual == expected["rows"]
        elif kind == "image_pixels":
            import warnings
            from PIL import ImageChops
            reference = synthetic_fixture(expected["fixture"])
            if not reference["mimeType"].startswith("image/"):
                return {"status":"BLOCKED","reason":"Reference must be an image fixture"}
            tolerance = float(expected.get("max_mean_error",0))
            if not 0 <= tolerance <= 255:
                return {"status":"BLOCKED","reason":"Invalid pixel tolerance"}
            with warnings.catch_warnings():
                warnings.simplefilter("error",Image.DecompressionBombWarning)
                with Image.open(path) as actual_image, Image.open(io.BytesIO(reference["buffer"])) as reference_image:
                    if actual_image.size != reference_image.size:
                        return {"status":"FAIL","reason":"Reference dimensions differ"}
                    from PIL import ImageStat
                    diff = ImageChops.difference(actual_image.convert("RGB"),reference_image.convert("RGB"))
                    error = sum(ImageStat.Stat(diff).mean)/3
            return {"status":"PASS" if error <= tolerance else "FAIL",
                    "scope":"RGB mean absolute pixel error","actual_error":error,"threshold":tolerance}
        else:
            return {"status":"NOT_TESTED","reason":"Unsupported comparison contract"}
        return {"status":"PASS" if matched else "FAIL","scope":kind}
    except Exception as exc:
        return {"status":"BLOCKED","reason":str(exc)[:200]}


async def discover_processing_controls(page):
    """Read-only heuristic discovery. Candidates are not permission to click."""
    import re
    controls = await page.locator('button,a[href],[role="button"],input[type="submit"]').evaluate_all("""els =>
        els.slice(0,300).map((el,index) => {
            const r=el.getBoundingClientRect(), s=getComputedStyle(el);
            return {index, label:(el.getAttribute('aria-label') || el.innerText || el.value || el.title || '').trim().slice(0,160),
                visible:!!(r.width && r.height && s.visibility !== 'hidden' && s.display !== 'none'),
                disabled:!!el.disabled || el.getAttribute('aria-disabled')==='true',
                download:el.hasAttribute('download'), tag:el.tagName.toLowerCase()};
        })""")
    patterns = {
        "upload": r"\b(upload|choose file|select file|browse files?)\b|फ़ाइल चुनें|अपलोड",
        "process": r"\b(convert|compress|resize|process|merge|split|extract|optimi[sz]e)\b|कन्वर्ट|प्रोसेस",
        "download": r"\b(download|save output|export)\b|डाउनलोड",
    }
    blocked = re.compile(r"\b(delete|remove|purchase|pay|subscribe|publish|send|share|install|checkout|account)\b",re.I)
    candidates = []
    for control in controls:
        if not control["visible"] or control["disabled"] or blocked.search(control["label"]):
            continue
        roles = [role for role,pattern in patterns.items() if re.search(pattern,control["label"],re.I)]
        if control["download"] and "download" not in roles:
            roles.append("download")
        if roles:
            candidates.append({**control,"roles":roles,"status":"NEEDS_REVIEW",
                               "reason":"Heuristic label or download attribute; identity and intent require validation"})
    return candidates[:60]


async def run_file_workflow(page, contract, *, authorized=False):
    """Run an explicitly approved per-tool contract; never click discovery guesses."""
    from urllib.parse import urlsplit
    results = {}
    def finish(status, reason):
        return {"status":status,"reason":reason,"stages":results}
    if not authorized or not isinstance(contract,dict):
        return finish("BLOCKED","Explicit workflow authorization required")
    required = ("origin","input","success","download","expected_format")
    if any(not isinstance(contract.get(k),str) or not contract[k].strip() for k in required):
        return finish("NOT_TESTED","Incomplete workflow contract")
    def same_origin():
        def key(url):
            p=urlsplit(url)
            return (p.scheme,p.hostname,p.port or (443 if p.scheme=="https" else 80))
        return key(page.url)==key(contract["origin"])
    try:
        if not same_origin():
            return finish("BLOCKED","Unexpected origin")
        baseline = await processing_baseline(page,contract["success"])
        if baseline:
            return finish("NOT_TESTED","Pre-existing success signal")
        results["selection"] = await upload_sample(page,contract["input"],authorized=True,
                                                   expected_origin=contract["origin"])
        if results["selection"]["status"]!="PASS":
            return finish(results["selection"]["status"],"Selection not verified")
        if contract.get("process"):
            control=page.locator(contract["process"])
            if not same_origin() or await control.count()!=1 or not await control.is_visible():
                return finish("BLOCKED","Processing control or origin not verified")
            await control.click(trial=True,timeout=5000)
            if not same_origin():
                return finish("BLOCKED","Origin changed")
            await control.click(timeout=5000)
            results["process_click"]={"status":"PASS","scope":"interaction only"}
        results["processing"]=await observe_processing(page,success_selector=contract["success"],
            error_selector=contract.get("error"),busy_selector=contract.get("busy"),
            timeout_ms=contract.get("timeout_ms",30000),baseline_success=baseline)
        if results["processing"]["status"]!="PASS":
            return finish(results["processing"]["status"],"Processing completion not verified")
        results["download"]=await verify_download(page,contract["download"],authorized=True,
            expected_origin=contract["origin"],expected_format=contract["expected_format"],
            expected_dimensions=contract.get("expected_dimensions"),expected_content=contract.get("expected_content"))
        d=results["download"]
        statuses=[d["status"]]
        for key in ("format_integrity","content_correctness"):
            value=d.get(key,{})
            statuses.append(value.get("status","NOT_TESTED") if isinstance(value,dict) else "NOT_TESTED")
        for status in ("FAIL","BLOCKED","NOT_TESTED"):
            if status in statuses:
                return finish(status,"Output verification incomplete or failed")
        return finish("PASS","All configured selection, completion and output checks passed")
    except Exception as exc:
        return finish("BLOCKED",str(exc)[:200])
