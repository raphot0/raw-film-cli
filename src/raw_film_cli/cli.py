# SPDX-FileCopyrightText: 2026 Raphael Schaller
# SPDX-License-Identifier: GPL-3.0-only
"""Develop camera RAW files with film simulations.

  film IMAGE.ARW                         develop one image
  film ~/Pictures/filmraws               develop RAWs in one folder
  film IMAGE.ARW --look 500t-noremjet    choose another look
  film IMAGE.ARW --preview               create a quick, small JPEG preview
  film ~/Pictures/filmraws --out OUTPUT  write results to another folder

For each RAW, create a full-resolution 16-bit TIFF and a JPEG of at most
4 MB in a "spektrafilm" subfolder. Originals are only read.
"""
import argparse
import io
import os
import pathlib
import sys
import time

import numpy as np
from PIL import Image

from spektrafilm import digest_params, init_params, simulate
from spektrafilm.utils.io import (
    _load_icc_profile, read_image_metadata, save_image_oiio, write_image_metadata)
from spektrafilm.utils.preview import resize_for_preview
from spektrafilm.utils.raw_file_processor import load_and_process_raw_file

from . import __version__

# Look: (film, print, antihalation override)
LOOKS = {
    "portra400": ("kodak_portra_400", "kodak_portra_endura", None),
    "portra800": ("kodak_portra_800", "kodak_portra_endura", None),
    "gold200": ("kodak_gold_200", "kodak_portra_endura", None),
    "250d": ("kodak_vision3_250d", "kodak_2383", None),
    "500t": ("kodak_vision3_500t", "kodak_2383", None),
    # Approximation: Kodak Vision3 500T without the anti-halation layer; not a measured profile.
    "500t-noremjet": ("kodak_vision3_500t", "kodak_2383", "no"),
}
RAW_SUFFIXES = {".arw", ".dng", ".cr2", ".cr3", ".nef", ".raf", ".orf", ".rw2"}
MAX_JPG_BYTES = 4_000_000
MIN_QUALITY = 80  # Resize rather than introduce grain artifacts below this quality.


def is_raw(path):
    return path.suffix.lower() in RAW_SUFFIXES and not path.name.startswith(".")


def collect(paths):
    """Return RAW files and the number of invalid inputs."""
    found, invalid = [], 0
    for path in map(pathlib.Path, paths):
        if path.is_dir():
            found += sorted(p for p in path.iterdir() if p.is_file() and is_raw(p))
        elif path.is_file() and is_raw(path):
            found.append(path)
        else:
            invalid += 1
            print(f"Not found or not a supported RAW file: {path}", file=sys.stderr)
    return found, invalid


def encode_jpg(image, limit):
    """Return the best-quality JPEG within the size limit, resizing only if needed."""
    icc = _load_icc_profile("sRGB", True)

    def encode(img, quality):
        buffer = io.BytesIO()
        img.save(buffer, "JPEG", quality=quality, icc_profile=icc)
        return buffer.getvalue()

    current = image
    while len(data := encode(current, MIN_QUALITY)) > limit:
        scale = max(0.5, min(0.95, (limit / len(data)) ** 0.5))
        current = image.resize(
            [max(1, round(side * scale)) for side in current.size], Image.LANCZOS)
    low, high = MIN_QUALITY, 95
    while low < high:
        middle = (low + high + 1) // 2
        candidate = encode(current, middle)
        if len(candidate) <= limit:
            low, data = middle, candidate
        else:
            high = middle - 1
    return data


def write_jpg(pixels, target, metadata):
    image = Image.fromarray((np.clip(pixels, 0, 1) * 255 + 0.5).astype(np.uint8))
    part = target.with_name(target.stem + ".part.jpg")
    limit = MAX_JPG_BYTES
    while True:
        part.write_bytes(encode_jpg(image, limit))
        write_image_metadata(str(part), metadata, saving_color_space="sRGB")
        excess = part.stat().st_size - MAX_JPG_BYTES
        if excess <= 0:
            break
        limit -= excess + 10_000  # Reserve space for metadata.
        if limit < 500_000:
            metadata, limit = None, MAX_JPG_BYTES - 50_000
    os.replace(part, target)


def write_tif(pixels, target, metadata):
    part = target.with_name(target.stem + ".part.tif")
    save_image_oiio(str(part), pixels, bit_depth=16, color_space="sRGB")
    write_image_metadata(str(part), metadata, saving_color_space="sRGB")
    os.replace(part, target)


def develop(source, args, targets):
    film, paper, antihalation = LOOKS[args.look]
    image = load_and_process_raw_file(
        source, white_balance=args.wb, output_colorspace="ProPhoto RGB")
    if args.preview:
        image = resize_for_preview(image, args.size)

    params = init_params(film_profile=film, print_profile=paper)
    if antihalation:
        params.film.info.antihalation = antihalation
    # Adjust brightness through print exposure; spektrafilm compensates for
    # camera.exposure_compensation_ev during printing.
    params.enlarger.print_exposure = 2.0 ** -args.ev
    params.film_render.halation.halation_amount = args.halation
    # Match the official GUI. Without these LUTs, a 24 MP image needs well over 16 GB RAM.
    params.settings.use_enlarger_lut = True
    params.settings.use_scanner_lut = True
    params.settings.lut_resolution = 17
    result = simulate(image, digest_params(params), digest_params_first=False)

    metadata = read_image_metadata(str(source))
    targets[0].parent.mkdir(parents=True, exist_ok=True)
    for target in targets:
        (write_tif if target.suffix == ".tif" else write_jpg)(result, target, metadata)


def targets_for(source, args):
    folder = pathlib.Path(args.out).expanduser() if args.out else source.parent / "spektrafilm"
    # Keep the extension in the name if files such as DSC1.ARW and DSC1.DNG coexist.
    twins = [p for p in source.parent.glob(source.stem + ".*") if is_raw(p)]
    stem = source.stem if len(twins) < 2 else source.name.replace(".", "_")
    if args.preview:
        return [folder / f"{stem}_{args.look}_preview.jpg"]
    return [folder / f"{stem}_{args.look}.tif", folder / f"{stem}_{args.look}.jpg"]


def _run():
    parser = argparse.ArgumentParser(
        prog="film", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", metavar="FILE_OR_FOLDER")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--look", choices=LOOKS, default="portra400")
    parser.add_argument("--preview", action="store_true", help="create a quick, small JPEG only")
    parser.add_argument("--size", type=int, default=1600, help="long edge of the preview in pixels")
    parser.add_argument("--out", metavar="FOLDER", help="output folder instead of 'spektrafilm' next to each RAW")
    parser.add_argument("--force", action="store_true", help="replace existing results")
    parser.add_argument("--ev", type=float, default=0.0, help="print exposure; positive is brighter, negative is darker")
    parser.add_argument("--halation", type=float, default=1.0, help="halation strength; 1 uses the profile value")
    parser.add_argument("--wb", choices=["as_shot", "daylight", "tungsten"], default="as_shot",
                        help="white balance")
    args = parser.parse_args()

    sources, failed = collect(args.paths)
    if not sources:
        print("No RAW files found.", file=sys.stderr)
        sys.exit(1)

    sources = list(dict.fromkeys(sources))
    names = [t for s in sources for t in targets_for(s, args)]
    if len(set(names)) < len(names):
        sys.exit("Duplicate output names: process the files separately with their own --out folders.")

    for number, source in enumerate(sources, 1):
        label = f"[{number}/{len(sources)}] {source.name}"
        targets = targets_for(source, args)
        if not args.force and all(t.exists() for t in targets):
            print(f"{label}: already exists, skipped (--force to replace)", flush=True)
            continue
        print(f"{label}: {args.look} ...", flush=True)
        start = time.time()
        try:
            develop(source, args, targets)
        except Exception as error:  # A bad image should not stop the batch.
            failed += 1
            print(f"  ERROR: {error!r}", file=sys.stderr, flush=True)
            continue
        for target in targets:
            print(f"  {target}  {target.stat().st_size / 1e6:.1f} MB", flush=True)
        print(f"  {time.time() - start:.0f}s", flush=True)
    sys.exit(1 if failed else 0)


def main():
    try:
        _run()
    except KeyboardInterrupt:
        sys.exit("\nAborted")


if __name__ == "__main__":
    main()
