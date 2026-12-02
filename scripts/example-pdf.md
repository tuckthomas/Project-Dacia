# Build the example PDFs

The renderer reads the shared Wallachia, Transylvania, and Olt report JSON files in `apps/web/public/reports` and writes a Family guide (`{id}-guide.pdf`) and Technical report (`{id}-technical.pdf`) for each case. The existing `wallachia.pdf` and `transylvania.pdf` URLs serve byte-identical copies of their technical editions. The web app serves these static files. ReportLab and the fonts are build tools.

On Debian 12, install the fonts and optional Poppler inspection tools. The reference build used Python 3.12, ReportLab 4.4.9, and `fonts-noto-core` 20201225-2.

```sh
sudo apt-get install fonts-noto-core poppler-utils
python3 -m venv /tmp/dacia-example-pdfs
/tmp/dacia-example-pdfs/bin/python -m pip install -r scripts/example-pdf-requirements.txt
```

From the repository root, regenerate the shared report data from the scientific results, then render the PDFs. `--check` renders into memory and compares the editions and aliases byte for byte using the installed renderer and fonts. Both scripts accept `--case wallachia`, `--case transylvania`, or `--case olt` to update one case.

```sh
python3 scripts/build_example_reports.py
/tmp/dacia-example-pdfs/bin/python scripts/build_example_pdfs.py
/tmp/dacia-example-pdfs/bin/python scripts/build_example_pdfs.py --check
python3 -m unittest discover -s tests/reports -v
```

The comparison figures start at zero. Every row displays the correct count and its own scored denominator. PDF metadata records the SHA-256 of the exact JSON source, uses a fixed timestamp, and includes the edition title. The technical provenance page also prints the SHA-256.

For other systems, pass `--font-dir` with the directory containing `NotoSans-Regular.ttf`, `NotoSans-Bold.ttf`, and `NotoSerifDisplay-Regular.ttf`. The reference font hashes follow. [Noto fonts](https://notofonts.github.io/)

```text
89c3c497f618fdaa0b2d1e98fef93582f28c71debd2c4a8cdf41f190ced2909d  NotoSans-Regular.ttf
e83493c945848ecd4a9ad0f6d19164541a0d3e23a9c952304a00a46e00272ac5  NotoSans-Bold.ttf
bcdc596729c24044e28c54815ecbe6004f83b10169a49a51160b22f59116249f  NotoSerifDisplay-Regular.ttf
```
