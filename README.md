> **Experimental (v0.1.0).** Tested only on macOS with Apple Silicon and Sony ARW files. Options and output may change at any time. No warranty. Keep backups of your RAW files.

# raw-film-cli

`film` develops camera RAW files with film and print simulations from
[spektrafilm](https://github.com/andreavolpato/spektrafilm). It reads the
original RAW files without modifying them. For each file, it writes a
full-resolution 16-bit sRGB TIFF and a JPEG of at most 4,000,000 bytes into a
`spektrafilm` folder beside the RAW. Use `--out` to choose another folder.
Existing results are skipped unless `--force` is specified. `--preview` writes
only a small JPEG.

## Installation

Install with [uv](https://docs.astral.sh/uv/), Python 3.13, and Git:

```sh
uv tool install --python 3.13 git+https://github.com/<owner>/raw-film-cli.git
```

## Usage

Develop one RAW file or every supported RAW file directly inside a folder
(folder scanning is not recursive):

```sh
film ~/Pictures/filmraws/DSC00016.ARW
film ~/Pictures/filmraws
```

Choose another look, write results to a separate folder, or make a preview:

```sh
film ~/Pictures/filmraws/DSC00016.ARW --look 500t-noremjet
film ~/Pictures/filmraws --out ~/Pictures/filmraws/processed
film ~/Pictures/filmraws/DSC00016.ARW --preview --size 800 --out ~/Pictures/filmraws/previews
```

## Looks

- `portra400` (default)
- `portra800`
- `gold200`
- `250d`
- `500t`
- `500t-noremjet` — an approximation of Kodak Vision3 500T with the
  anti-halation layer removed; it is not a measured profile.

## Options

| Option | Description |
| --- | --- |
| `--look LOOK` | Choose one of the looks listed above. |
| `--preview` | Write only a small JPEG preview. |
| `--size PIXELS` | Set the preview's long edge in pixels (default: 1600). |
| `--out FOLDER` | Write output to this folder instead of `spektrafilm` beside each RAW. |
| `--force` | Replace existing results instead of skipping them. |
| `--ev VALUE` | Adjust print exposure; positive values are brighter and negative values are darker. |
| `--halation VALUE` | Set halation strength (default: 1, the profile value). |
| `--wb MODE` | Select `as_shot`, `daylight`, or `tungsten` white balance. |
| `--version` | Print the installed version. |
| `--help` | Show help. |

## Limitations

- Edits made in Lightroom or other editors are ignored; development starts
  from the unedited RAW.
- On an M1 Pro with 16 GB RAM, a 24 MP image takes about 2 to 3 minutes,
  reaches 12 to 13 GB peak memory, and produces a TIFF of about 135 MB. Run
  only one instance at a time.
- Auto exposure is centre-weighted. Bright skies can make daylight shots too
  dark (try `--ev 0.5`), while moonlit scenes can come out like daylight (try
  `--ev -0.6`). `--ev` changes print exposure, so `0.5` is already a clear step.
- DNG, CR2, CR3, NEF, RAF, ORF, and RW2 are accepted but untested.

## Credits and license

raw-film-cli is licensed under GPL-3.0-only.

It uses [spektrafilm](https://github.com/andreavolpato/spektrafilm) by Andrea
Volpato, licensed under GPLv3. The spektrafilm film and print profiles are
licensed under CC BY-SA 4.0. They are not included here; they are installed
with spektrafilm. See the
[spektrafilm license](https://github.com/andreavolpato/spektrafilm/blob/main/SPEKTRAFILM_LICENSE.txt).

This is an unofficial project, not affiliated with or endorsed by Andrea
Volpato, Kodak, Fujifilm, or CineStill. Film names are trademarks of their
owners and are used only to describe the simulated stock.
