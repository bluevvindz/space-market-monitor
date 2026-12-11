"""Earth imagery for the globe from NASA GIBS (public domain; credit "NASA Earth Observatory / GIBS").

Day: Blue Marble Next Generation (land, sea, ice). Night: Black Marble city lights. Both change only when
NASA reissues them, so this runs about once a month. Stored on the public branch as JPEGs at two sizes.
"""
from __future__ import annotations

import io

import pandas as pd
from PIL import Image

from orbit.core import SourceError, SourceResult, raw_dir, utcnow, write_parquet

WMS = ("https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0"
       "&LAYERS={layer}&STYLES=&CRS=EPSG:4326&BBOX=-90,-180,90,180&WIDTH=4096&HEIGHT=2048&FORMAT=image/jpeg")
LAYERS = {"day": ["BlueMarble_NextGeneration", "BlueMarble_ShadedRelief_Bathymetry"],
          "night": ["VIIRS_Black_Marble", "VIIRS_CityLights_2012"]}


def _fetch(http, layer: str) -> Image.Image:
    r = http.get(WMS.format(layer=layer), retries=2, timeout=180)
    data = getattr(r, "content", None) or r.text.encode("latin-1")
    try:
        im = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as e:
        raise SourceError(f"GIBS {layer}: not an image ({data[:120]!r})") from e
    if im.size != (4096, 2048):
        raise SourceError(f"GIBS {layer}: unexpected size {im.size}")
    # a blank/error tile is nearly one flat color
    lo, hi = im.convert("L").resize((64, 32)).getextrema()
    if hi - lo < 40:
        raise SourceError(f"GIBS {layer}: image looks blank")
    return im


def run(cfg: dict, http) -> SourceResult:
    d = raw_dir("nasa_textures")
    rows = []
    for kind, layers in LAYERS.items():
        err = None
        for layer in layers:
            try:
                im = _fetch(http, layer)
                break
            except SourceError as e:
                err = e
        else:
            raise err
        for w in (4096, 2048):
            out = im if w == 4096 else im.resize((w, w // 2), Image.LANCZOS)
            out.save(d / f"earth-{kind}-{w}.jpg", quality=84 if w == 4096 else 86, optimize=True, progressive=True)
        rows.append({"kind": kind, "layer": layer, "fetched_at": utcnow().isoformat()})
    write_parquet(pd.DataFrame(rows), d / "data.parquet")
    return SourceResult(rows=len(rows), detail={r["kind"]: r["layer"] for r in rows})
