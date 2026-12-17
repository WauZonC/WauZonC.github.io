"""Small metadata-free placeholders from the already published photo pool."""
import base64
import io
import json
from pathlib import Path

from PIL import Image

previews = {}
for path in (Path(__file__).resolve().parents[1] / "public/images/backgrounds").glob("*.jpg"):
    with Image.open(path) as image:
        image.thumbnail((32, 32))
        preview = io.BytesIO()
        image.convert("RGB").save(preview, format="JPEG", quality=55, optimize=True)
        previews[path.stem] = "data:image/jpeg;base64," + base64.b64encode(preview.getvalue()).decode()

print(json.dumps(previews))
