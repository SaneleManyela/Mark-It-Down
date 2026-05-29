import html
import io
from pathlib import Path
from typing import Final, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from ._markitdown import MarkItDown
from ._stream_info import StreamInfo


MAX_UPLOAD_BYTES: Final[int] = 25 * 1024 * 1024


def create_app() -> FastAPI:
    app = FastAPI(title="MarkItDown PDF Upload", version="1.0")

    @app.get("/", response_class=HTMLResponse)
    async def home() -> str:
        return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>MarkItDown PDF Upload</title>
  <style>
    :root {
      --bg: #f7f7f2;
      --panel: #ffffff;
      --ink: #182028;
      --accent: #136f63;
      --accent-2: #0f4c5c;
      --warn: #b22222;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: "Segoe UI", Tahoma, Geneva, Verdana, sans-serif;
      color: var(--ink);
      background: radial-gradient(circle at 15% 20%, #fff7d6 0, transparent 40%),
                  radial-gradient(circle at 85% 80%, #d9f0e9 0, transparent 35%),
                  var(--bg);
      display: grid;
      place-items: center;
      padding: 1rem;
    }
    .card {
      width: min(720px, 100%);
      background: var(--panel);
      border: 1px solid #dde4e7;
      border-radius: 18px;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.08);
      padding: 1.2rem;
    }
    h1 {
      margin: 0;
      line-height: 1.1;
      font-size: clamp(1.3rem, 3.5vw, 2.1rem);
      color: var(--accent-2);
    }
    p {
      margin: 0.55rem 0 0;
      color: #3b4a54;
    }
    form {
      margin-top: 1rem;
      display: grid;
      gap: 0.8rem;
    }
    .row {
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      align-items: center;
    }
    input[type="file"] {
      width: 100%;
      border: 1px dashed #9bb4bc;
      border-radius: 10px;
      padding: 0.8rem;
      background: #f9fcfd;
    }
    button {
      border: 0;
      border-radius: 10px;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      color: white;
      font-weight: 600;
      padding: 0.75rem 1.1rem;
      cursor: pointer;
    }
    .note {
      margin-top: 0.3rem;
      font-size: 0.95rem;
      color: #57636c;
    }
    .check {
      display: flex;
      align-items: center;
      gap: 0.45rem;
      font-size: 0.96rem;
      color: #2f3d46;
    }
    .danger {
      color: var(--warn);
      font-weight: 600;
    }
    @media (max-width: 520px) {
      .card { padding: 1rem; }
    }
  </style>
</head>
<body>
  <main class="card">
    <h1>Upload a PDF to Convert to Markdown</h1>
    <p>Choose a .pdf file and MarkItDown will return the converted Markdown text.</p>
    <form action="/convert" method="post" enctype="multipart/form-data">
      <input type="file" name="pdf" accept="application/pdf,.pdf" required />
      <label class="check">
        <input type="checkbox" name="download" value="true" checked />
        Download as .md file
      </label>
      <div class="row">
        <button type="submit">Convert PDF</button>
      </div>
      <p class="note">Max upload size: 25 MB</p>
    </form>
    <p class="note danger">Only local uploads are accepted on this page.</p>
  </main>
</body>
</html>
"""

    @app.post("/convert")
    async def convert_pdf(
      pdf: UploadFile = File(...),
      download: Optional[str] = Form(None),
    ) -> Response:
        filename = (pdf.filename or "").strip()
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only .pdf files are supported.")

        data = await pdf.read()
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File is too large. Max size is {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
            )

        # Convert from an in-memory byte stream to satisfy converter BinaryIO expectations.
        stream = io.BytesIO(data)

        try:
            md = MarkItDown()
            result = md.convert_stream(
                stream,
                stream_info=StreamInfo(filename=filename, extension=".pdf", mimetype="application/pdf"),
            )

            should_download = download is not None

            if not should_download:
              return PlainTextResponse(content=result.markdown, media_type="text/plain; charset=utf-8")

            output_name = f"{Path(filename).stem or 'converted'}.md"
            headers = {
              "Content-Disposition": f'attachment; filename="{output_name}"'
            }
            return Response(
              content=result.markdown.encode("utf-8"),
              media_type="text/markdown; charset=utf-8",
              headers=headers,
            )
        except Exception as exc:
            safe_msg = html.escape(str(exc))
            raise HTTPException(
                status_code=500,
                detail=f"Failed to convert PDF: {safe_msg}",
            ) from exc
        finally:
            await pdf.close()

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8080)
