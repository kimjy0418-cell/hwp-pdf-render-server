import asyncio
import os
import pathlib
import shutil
import subprocess
import tempfile
import urllib.parse
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.background import BackgroundTask

app = FastAPI(title="HWP to PDF Viewer Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

convert_lock = asyncio.Semaphore(1)
MAX_FILE_SIZE = 30 * 1024 * 1024  # 30MB
BASE_DIR = pathlib.Path(__file__).parent


def run_libreoffice_convert(input_path: str, output_dir: str, profile_dir: str) -> str:
    env = os.environ.copy()
    env["SAL_DISABLESKIA"] = "1"
    env["_JAVA_OPTIONS"] = "-Xms32m -Xmx160m"
    env["HOME"] = output_dir

    cmd = [
        "soffice",
        "--headless",
        "--nologo",
        "--nofirststartwizard",
        "--norestore",
        f"-env:UserInstallation=file://{profile_dir}",
        "--convert-to",
        "pdf",
        "--outdir",
        output_dir,
        input_path,
    ]

    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=95,
        env=env,
    )

    stem = pathlib.Path(input_path).stem
    pdf_path = os.path.join(output_dir, f"{stem}.pdf")

    if not os.path.exists(pdf_path):
        err_msg = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"PDF 변환에 실패했습니다. {err_msg[:300]}")

    return pdf_path


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def index():
    html_file = BASE_DIR / "static" / "index.html"
    return HTMLResponse(content=html_file.read_text(encoding="utf-8"))


@app.get("/manifest.json")
async def manifest():
    return JSONResponse(
        content={
            "name": "한글 PDF 뷰어",
            "short_name": "한글뷰어",
            "start_url": "/",
            "display": "standalone",
            "background_color": "#0f172a",
            "theme_color": "#1e293b",
            "icons": [
                {
                    "src": "/icon.svg",
                    "sizes": "any",
                    "type": "image/svg+xml",
                    "purpose": "any maskable",
                }
            ],
            "share_target": {
                "action": "/share-target",
                "method": "POST",
                "enctype": "multipart/form-data",
                "params": {
                    "files": [
                        {
                            "name": "file",
                            "accept": [
                                ".hwp",
                                ".hwpx",
                                "application/x-hwp",
                                "application/haansofthwp",
                                "application/vnd.hancom.hwp",
                                "application/vnd.hancom.hwpx",
                                "application/hwp+zip",
                                "application/octet-stream",
                            ],
                        }
                    ]
                },
            },
        }
    )


@app.get("/icon.svg")
async def icon_svg():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="108" fill="#1e293b"/>
  <rect x="96" y="72" width="320" height="368" rx="32" fill="#ffffff"/>
  <rect x="140" y="132" width="160" height="24" rx="12" fill="#3b82f6"/>
  <rect x="140" y="184" width="232" height="18" rx="9" fill="#94a3b8"/>
  <rect x="140" y="224" width="200" height="18" rx="9" fill="#94a3b8"/>
  <rect x="140" y="292" width="232" height="96" rx="16" fill="#eff6ff" stroke="#3b82f6" stroke-width="6"/>
  <text x="256" y="354" font-family="sans-serif" font-size="48" font-weight="bold" fill="#1d4ed8" text-anchor="middle">HWP</text>
</svg>"""
    return Response(content=svg, media_type="image/svg+xml")


@app.get("/sw.js")
async def service_worker():
    js = """
self.addEventListener('install', (event) => {
  self.skipWaiting();
});
self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (event.request.method === 'POST' && url.pathname === '/share-target') {
    event.respondWith((async () => {
      const formData = await event.request.formData();
      const file = formData.get('file');
      const cache = await caches.open('shared-hwp-cache');
      if (file) {
        const headers = new Headers({
          'Content-Type': file.type || 'application/octet-stream',
          'X-File-Name': encodeURIComponent(file.name || 'shared.hwp')
        });
        await cache.put('/shared-file', new Response(file, { headers }));
      }
      return Response.redirect('/?shared=1', 303);
    })());
  }
});
"""
    return Response(content=js, media_type="application/javascript")


@app.post("/api/convert")
async def convert_hwp_to_pdf(file: UploadFile = File(...)):
    filename = file.filename or "document.hwp"
    ext = pathlib.Path(filename).suffix.lower()

    if ext not in {".hwp", ".hwpx"}:
        raise HTTPException(status_code=400, detail=".hwp 또는 .hwpx 파일만 지원합니다.")

    tmpdir = tempfile.mkdtemp(prefix="hwpconv_")
    input_path = os.path.join(tmpdir, f"input{ext}")
    profile_dir = os.path.join(tmpdir, "profile")
    os.makedirs(profile_dir, exist_ok=True)

    try:
        total_size = 0
        with open(input_path, "wb") as f:
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(status_code=413, detail="파일 크기는 30MB 이하만 가능합니다.")
                f.write(chunk)

        if total_size == 0:
            raise HTTPException(status_code=400, detail="빈 파일입니다.")

        async with convert_lock:
            pdf_path = await asyncio.to_thread(
                run_libreoffice_convert, input_path, tmpdir, profile_dir
            )

        out_name = f"{pathlib.Path(filename).stem}.pdf"
        encoded_name = urllib.parse.quote(out_name)

        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            background=BackgroundTask(shutil.rmtree, tmpdir, True),
            headers={
                "Content-Disposition": f"inline; filename*=UTF-8''{encoded_name}",
                "Cache-Control": "no-store",
            },
        )
    except HTTPException:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise
    except subprocess.TimeoutExpired:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise HTTPException(status_code=504, detail="문서 용량이 커서 변환 시간이 초과되었습니다.")
    except Exception as exc:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise HTTPException(
            status_code=500,
            detail=f"문서 변환 실패 (암호화·배포용 문서이거나 손상된 파일일 수 있습니다): {exc}",
        )
