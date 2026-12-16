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
    raise ValueError("Unsupported synthetic fixture type")
