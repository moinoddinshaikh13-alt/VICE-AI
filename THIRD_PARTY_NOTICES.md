# Third-party notices

## fpdf2

VICE uses **fpdf2 2.9.0** for text-only searchable PDF export.

- License: GNU Lesser General Public License v3.0 (LGPL-3.0-only).
- Upstream: https://github.com/py-pdf/fpdf2
- The upstream license text is included at `third_party_licenses/fpdf2-LGPL-3.0.txt`.
- VICE installs this package with `pip install --no-deps -r pdf-requirements.txt`. This is deliberate: Pillow is used only by fpdf2's optional image-embedding functionality, which VICE does not call. Image decoding/capture is handled by the separate Qt/MSS pipeline. The document extras install fontTools and uharfbuzz for Unicode font embedding and Devanagari shaping.
- Do not change the PDF installer to install fpdf2 with dependency resolution; doing so would reintroduce Pillow into the runtime dependency graph.
