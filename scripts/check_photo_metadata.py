"""Read-only EXIF/GPS gate. Report counts only, never metadata values."""

import sys
import warnings
from pathlib import Path

from PIL import Image


def main(paths: list[str]) -> int:
    if not paths:
        print("ERROR: no photos supplied for metadata verification", file=sys.stderr)
        return 1
    failed = False
    for name in paths:
        path = Path(name)
        try:
            with warnings.catch_warnings():
                # Corrupt metadata must not silently disappear during parsing.
                warnings.simplefilter("error")
                with Image.open(path) as image:
                    image.verify()
                with Image.open(path) as image:
                    image.load()
                    exif = image.getexif()
                    exif_count = len(exif)
                    gps_count = len(exif.get_ifd(0x8825))
                    xmp_present = bool(image.info.get("xmp") or image.info.get("XML:com.adobe.xmp"))
            if exif_count or gps_count or xmp_present:
                print(
                    f"ERROR: {path.name}: EXIF {exif_count} tags / GPS {gps_count} fields"
                    f" / XMP {'present' if xmp_present else 'absent'}; re-import with add:background",
                    file=sys.stderr,
                )
                failed = True
        except Exception as error:
            # Exception text can contain metadata; emit the class, not its contents.
            print(f"ERROR: {path.name}: cannot verify image ({type(error).__name__})", file=sys.stderr)
            failed = True
    if not failed:
        print(f"metadata: {len(paths)} photo(s) verified; EXIF/GPS/XMP clean")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
