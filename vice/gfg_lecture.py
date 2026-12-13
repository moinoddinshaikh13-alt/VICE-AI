"""GFG lecture capture, transcript segmentation, and study-note exports."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import re
import os
import time
from pathlib import Path
from xml.sax.saxutils import escape


@dataclass(frozen=True)
class TranscriptSegment:
    start_time: str
    end_time: str
    text: str
    kind: str
    engine: str = ""
    language: str | None = None


_KIND_PATTERNS = (
    ("definition", re.compile(r"\b(is defined as|means|refers to|definition of)\b", re.I)),
    ("example", re.compile(r"\b(for example|for instance|example|suppose|consider)\b", re.I)),
    ("procedure", re.compile(r"\b(algorithm|procedure|step\s*\d+|first,|next,|finally,)\b", re.I)),
    ("student_interaction", re.compile(r"\b(student asked|student question|question from a student|someone asked|in the chat.*asked)\b", re.I)),
    ("warning", re.compile(r"\b(important|注意|remember|be careful|warning|note that)\b", re.I)),
)
_FORMULA = re.compile(r"(=|≤|≥|≠|→|∑|√|\bO\s*\([^)]*\))")


def classify_transcript(text):
    """Classify only explicit language patterns; never invent missing content."""
    value = str(text or "").strip()
    if not value:
        return "unclear"
    if _FORMULA.search(value):
        return "formula"
    for kind, pattern in _KIND_PATTERNS:
        if pattern.search(value):
            return kind
    return "explanation"


def _safe_slug(value, limit=70):
    text = re.sub(r"[^A-Za-z0-9._-]+", "-", str(value or "").strip()).strip("-.")
    return (text[:limit] or "class").strip("-.") or "class"


def build_study_notes(workflow, segments, *, audio_capture_used=True):
    """Build transcript-grounded sections; no generated facts or quiz answers."""
    items = list(segments or [])
    headings = {
        "definition": "Definitions",
        "formula": "Formulas and expressions",
        "example": "Examples",
        "procedure": "Algorithms and procedures",
        "student_interaction": "Questions and student interactions (speaker not independently identified)",
        "warning": "Important notes and warnings",
        "explanation": "Instructor explanations",
        "unclear": "Unclear audio and items to revisit",
    }
    grouped = {key: [] for key in headings}
    for item in items:
        kind = item.kind if item.kind in grouped else "explanation"
        grouped[kind].append(item)
    topics = []
    for item in items:
        match = re.search(
            r"\b(?:today(?:'s)? topic is|today we(?:'ll| will) cover|chapter|topic:)\s*([^.!?]{3,100})",
            item.text, re.I,
        )
        if match:
            topic = match.group(1).strip(" :-")
            if topic and topic not in topics:
                topics.append(topic)
    return {
        "course_name": workflow.course_name,
        "class_title": workflow.class_title,
        "scheduled_start": workflow.scheduled_start.isoformat(),
        "actual_join_time": workflow.joined_at,
        "class_end_time": workflow.class_ended_at,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "audio_capture_used": bool(audio_capture_used),
        "topics": topics,
        "sections": [
            {"title": headings[key], "kind": key, "items": grouped[key]}
            for key in headings if grouped[key]
        ],
        "transcript": items,
    }


def render_notes_markdown(notes):
    lines = [
        f"# {notes['course_name']} — {notes['class_title']}",
        "",
        f"- Scheduled start: {notes['scheduled_start']}",
        f"- Actual join time: {notes['actual_join_time'] or 'Not recorded'}",
        f"- Class end time: {notes['class_end_time'] or 'Not recorded'}",
        f"- Notes generated: {notes['generated_at']}",
        f"- Lecture audio captured: {'Yes' if notes['audio_capture_used'] else 'No'}",
        "",
        "## Topics explicitly mentioned",
    ]
    if notes["topics"]:
        lines.extend(f"- {topic}" for topic in notes["topics"])
    else:
        lines.append("- No explicit topic heading was confidently identified in the transcript.")
    for section in notes["sections"]:
        lines.extend(["", f"## {section['title']}"])
        for item in section["items"]:
            stamp = f"{item.start_time} – {item.end_time}"
            if item.text:
                lines.append(f"- **[{stamp}]** {item.text}")
            else:
                lines.append(f"- **[{stamp}]** Audio could not be transcribed; revisit this portion.")
    lines.extend(["", "## Full timestamped transcript"])
    if notes["transcript"]:
        for item in notes["transcript"]:
            text = item.text if item.text else "[Unclear / inaudible audio — review this timestamp]"
            lines.append(f"- **[{item.start_time} – {item.end_time}]** {text}")
    else:
        lines.append("- No transcript was captured for this class.")
    lines.extend([
        "", "> These notes are organized from locally transcribed lecture audio. "
        "They do not invent missing explanations, examples, formulas, or answers.", "",
    ])
    return "\n".join(lines)


def save_notes_markdown(notes, destination):
    target = Path(destination).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as output:
        output.write(render_notes_markdown(notes))
    return target


def _contains_devanagari(value):
    return bool(re.search(r"[\u0900-\u097F]", str(value or "")))


def _find_devanagari_font():
    """Find an installed Devanagari OpenType font for correctly shaped PDF text."""
    candidates = []
    configured = os.environ.get("VICE_DEVANAGARI_FONT")
    if configured:
        candidates.append(Path(configured).expanduser())

    windows_root = Path(
        os.environ.get("WINDIR") or os.environ.get("SystemRoot") or "C:/Windows"
    )
    candidates.extend(
        windows_root / "Fonts" / name
        for name in ("Nirmala.ttf", "NirmalaUI.ttf", "mangal.ttf")
    )
    candidates.extend((
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/truetype/indic/NotoSansDevanagari-Regular.ttf"),
    ))
    return next((path for path in candidates if path.is_file()), None)


def save_notes_pdf(notes, destination):
    """Create a searchable text PDF with ReportLab; never overwrite an existing file."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, KeepTogether,
        )
    except ImportError as exc:
        raise RuntimeError(
            "PDF export requires ReportLab 5.1.3. Install voice-optional-requirements.txt."
        ) from exc

    target = Path(destination).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    searchable_text = [
        notes.get("course_name", ""),
        notes.get("class_title", ""),
        *notes.get("topics", []),
    ]
    for section in notes.get("sections", []):
        searchable_text.append(section.get("title", ""))
        searchable_text.extend(getattr(item, "text", "") for item in section.get("items", []))
    searchable_text.extend(
        getattr(item, "text", "") for item in notes.get("transcript", [])
    )

    font_name = "Helvetica"
    shaping = False
    if any(_contains_devanagari(value) for value in searchable_text):
        font_path = _find_devanagari_font()
        if font_path is None:
            raise RuntimeError(
                "This lecture contains Devanagari text, but no supported font was found. "
                "Install Windows Nirmala UI or Noto Sans Devanagari, or set VICE_DEVANAGARI_FONT."
            )
        try:
            import uharfbuzz  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "Devanagari PDF shaping is unavailable. Run setup_gfg.bat to install "
                "the pinned ReportLab shaping dependency."
            ) from exc
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        font_name = "VICEDevanagari"
        try:
            pdfmetrics.getFont(font_name)
        except KeyError:
            pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
        pdfmetrics.registerFontFamily(
            font_name, normal=font_name, bold=font_name,
            italic=font_name, boldItalic=font_name,
        )
        shaping = True

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ViceTitle", parent=styles["Title"], alignment=TA_CENTER,
        fontSize=17, leading=22, spaceAfter=8 * mm,
        fontName=font_name, shaping=shaping,
    )
    section_style = ParagraphStyle(
        "ViceSection", parent=styles["Heading2"], fontSize=12,
        leading=15, spaceBefore=5 * mm, spaceAfter=2 * mm,
        fontName=font_name, shaping=shaping,
    )
    body_style = ParagraphStyle(
        "ViceBody", parent=styles["BodyText"], fontSize=9.2,
        leading=13, spaceAfter=2 * mm, wordWrap="CJK",
        fontName=font_name, shaping=shaping,
    )
    small_style = ParagraphStyle(
        "ViceStamp", parent=body_style, fontSize=8, textColor=colors.HexColor("#526174"),
    )
    story = [
        Paragraph(escape(f"{notes['course_name']} — {notes['class_title']}"), title_style),
        Paragraph(f"<b>Scheduled:</b> {escape(notes['scheduled_start'])}", body_style),
        Paragraph(f"<b>Actual join:</b> {escape(notes['actual_join_time'] or 'Not recorded')}", body_style),
        Paragraph(f"<b>Class ended:</b> {escape(notes['class_end_time'] or 'Not recorded')}", body_style),
        Paragraph(f"<b>Generated:</b> {escape(notes['generated_at'])}", body_style),
        Paragraph(
            f"<b>Lecture audio captured:</b> {'Yes' if notes['audio_capture_used'] else 'No'}",
            body_style,
        ),
        Spacer(1, 3 * mm),
        Paragraph("Topics explicitly mentioned", section_style),
    ]
    topics = notes["topics"] or ["No explicit topic heading was confidently identified."]
    for topic in topics:
        story.append(Paragraph("• " + escape(topic), body_style))
    for section in notes["sections"]:
        story.append(Paragraph(escape(section["title"]), section_style))
        for item in section["items"]:
            stamp = escape(f"{item.start_time} – {item.end_time}")
            text = escape(item.text or "[Unclear / inaudible audio — review this timestamp]")
            story.append(KeepTogether([
                Paragraph(stamp, small_style),
                Paragraph(text, body_style),
            ]))
    story.append(Paragraph("Full timestamped transcript", section_style))
    for item in notes["transcript"]:
        stamp = escape(f"{item.start_time} – {item.end_time}")
        text = escape(item.text or "[Unclear / inaudible audio — review this timestamp]")
        story.append(Paragraph(f"<font color='#526174'>{stamp}</font><br/>{text}", body_style))
    if not notes["transcript"]:
        story.append(Paragraph("No transcript was captured for this class.", body_style))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "Notes are organized from local transcription. Missing audio is marked for review; "
        "no lecture content or answers have been invented.", small_style
    ))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont(font_name, 8)
        canvas.setFillColor(colors.HexColor("#526174"))
        canvas.drawString(18 * mm, 12 * mm, "VICE AI • GFG Lecture Notes")
        canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"Page {document.page}")
        canvas.restoreState()

    if target.exists():
        raise FileExistsError(f"Refusing to overwrite existing notes PDF: {target}")
    created = False
    try:
        with target.open("xb") as output:
            created = True
            doc = SimpleDocTemplate(
                output, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
                topMargin=18 * mm, bottomMargin=20 * mm, title=notes["class_title"],
                author="VICE AI",
            )
            doc.build(story, onFirstPage=footer, onLaterPages=footer)
    except FileExistsError:
        raise
    except Exception:
        if created:
            target.unlink(missing_ok=True)
        raise
    return target


class GFGLectureAudioSession:
    """Connect the GFG workflow's permission gate to loopback capture and local ASR."""

    def __init__(
        self, workflow, *, class_audio_permitted, user_opted_in,
        speaker_id=None, asr_engine="auto", language=None,
        capture_factory=None, transcriber=None, consent_check=None,
    ):
        self.workflow = workflow
        self.class_audio_permitted = class_audio_permitted
        self.user_opted_in = user_opted_in
        self.speaker_id = speaker_id
        self.asr_engine = asr_engine
        self.language = language
        self.capture_factory = capture_factory
        self.transcriber = transcriber
        self.consent_check = consent_check
        self._last_consent_check = 0.0
        self.capture = None
        self.capture_started = False
        self.capture_error = ""
        self.segments = []
        self._last_drop_count = 0
        self._previous_prompt = ""

    def _new_capture(self):
        factory = self.capture_factory
        if factory is None:
            from .gfg_audio import LoopbackAudioCapture
            factory = LoopbackAudioCapture
        return factory(
            class_audio_permitted=self.class_audio_permitted,
            user_opted_in=self.user_opted_in,
            speaker_id=self.speaker_id,
        )

    def start(self):
        if self.workflow.state == "JOIN_VERIFIED":
            allowed = self.workflow.authorize_audio_capture(
                class_audio_permitted=self.class_audio_permitted,
                user_opted_in=self.user_opted_in,
            )
            if not allowed:
                return False
        elif self.workflow.state in {"MONITORING", "AUDIO_CAPTURE_ACTIVE"}:
            # A scheduled process may restart after Windows resumes or a
            # transient worker failure. Reopen loopback only when the original
            # class-level authorization is still recorded and both current
            # permission/opt-in settings remain enabled.
            if not self.workflow.audio_capture_authorized:
                return False
            if not (self.class_audio_permitted and self.user_opted_in):
                self.workflow.revoke_audio_capture(
                    "Provider permission or user opt-in was revoked; no further lecture audio will be captured."
                )
                return False
        else:
            raise RuntimeError("Lecture capture requires verified class attendance.")
        candidate = None
        try:
            candidate = self._new_capture()
            candidate.start()
            self.capture = candidate
            self.capture_started = True
            self.capture_error = ""
            return True
        except Exception as exc:
            if candidate is not None:
                try:
                    candidate.stop()
                except Exception:
                    pass
            self.capture = None
            recovered = self.recover_capture(f"Initial loopback start failed: {exc}")
            if recovered:
                self.capture_started = True
                return True
            return False

    def recover_capture(self, reason="Lecture loopback capture stopped unexpectedly"):
        """Restart output loopback up to three times without leaving a verified class."""
        if not self.workflow.audio_capture_authorized:
            raise RuntimeError("Loopback recovery requires previously authorized audio capture.")
        if self.workflow.state not in {"AUDIO_CAPTURE_ACTIVE", "MONITORING", "RECOVERING"}:
            raise RuntimeError("Loopback recovery is only valid during active lecture capture or monitoring.")
        previous = self.capture
        self.capture = None
        if previous is not None:
            try:
                previous.stop()
            except Exception:
                pass

        while self.workflow.state in {"AUDIO_CAPTURE_ACTIVE", "MONITORING", "RECOVERING"}:
            attempt = self.workflow.start_recovery(reason)
            if attempt is None:
                break
            candidate = None
            try:
                candidate = self._new_capture()
                candidate.start()
                self.capture = candidate
                self.capture_started = True
                self.capture_error = ""
                self.workflow.recovery_succeeded(
                    "A new WASAPI loopback recorder opened and passed its startup check."
                )
                return True
            except Exception as exc:
                if candidate is not None:
                    try:
                        candidate.stop()
                    except Exception:
                        pass
                self.capture = None
                self.workflow.recovery_failed(str(exc))
                if self.workflow.state == "NEEDS_USER_ACTION":
                    break

        self.capture_error = str(reason)
        self.capture = None
        self.workflow.abandon_audio_capture(
            f"Loopback capture was stopped after bounded recovery attempts: {reason}"
        )
        return False

    def process_next(self, timeout=1.0):
        if self.capture is None:
            return None
        if self.consent_check is not None:
            now = time.monotonic()
            if now - self._last_consent_check >= 10.0:
                self._last_consent_check = now
                try:
                    consent_active = self.consent_check() is True
                except Exception:
                    consent_active = False
                if not consent_active:
                    # Do not transcribe queued chunks after consent is withdrawn.
                    self.stop_capture()
                    self.capture = None
                    if self.workflow.audio_capture_authorized:
                        self.workflow.revoke_audio_capture(
                            "Provider permission or user opt-in was withdrawn during the class; "
                            "capture stopped and unprocessed audio chunks were discarded."
                        )
                    return None
        try:
            chunk = self.capture.get_chunk(timeout=timeout)
        except Exception as exc:
            recovered = self.recover_capture(str(exc))
            if recovered:
                return None
            now = datetime.now(timezone.utc).isoformat()
            segment = TranscriptSegment(
                start_time=now, end_time=now,
                text="Loopback capture stopped after repeated device failures; subsequent lecture audio was not transcribed.",
                kind="unclear",
            )
            self.segments.append(segment)
            return segment
        if chunk is None:
            return None
        if chunk.dropped_before > self._last_drop_count:
            self.segments.append(TranscriptSegment(
                start_time=chunk.start_time, end_time=chunk.start_time, text="",
                kind="unclear",
            ))
            self._last_drop_count = chunk.dropped_before
        try:
            transcriber = self.transcriber
            if transcriber is None:
                from .asr import transcribe_audio
                transcriber = transcribe_audio
            result = transcriber(
                chunk.samples, engine=self.asr_engine, language=self.language,
                initial_prompt=self._previous_prompt[-500:],
            )
            text = str(getattr(result, "text", "") or "").strip()
            if not text:
                raise RuntimeError("ASR returned an empty transcript.")
            segment = TranscriptSegment(
                start_time=chunk.start_time, end_time=chunk.end_time,
                text=text, kind=classify_transcript(text),
                engine=str(getattr(result, "engine", "")),
                language=getattr(result, "language", None),
            )
            self._previous_prompt = (self._previous_prompt + " " + text).strip()[-1000:]
        except Exception:
            segment = TranscriptSegment(
                start_time=chunk.start_time, end_time=chunk.end_time,
                text="", kind="unclear",
            )
        self.segments.append(segment)
        return segment

    def stop_capture(self):
        if self.capture is not None:
            self.capture.stop()

    def drain_pending(self):
        """Transcribe all already-buffered chunks after the capture stream stops."""
        if self.capture is None:
            return
        while True:
            try:
                chunk = self.capture.get_chunk(timeout=0)
            except Exception:
                break
            if chunk is None:
                break
            # Keep the same transcript logic without waiting for new capture.
            if chunk.dropped_before > self._last_drop_count:
                self.segments.append(TranscriptSegment(
                    start_time=chunk.start_time, end_time=chunk.start_time,
                    text="", kind="unclear",
                ))
                self._last_drop_count = chunk.dropped_before
            try:
                transcriber = self.transcriber
                if transcriber is None:
                    from .asr import transcribe_audio
                    transcriber = transcribe_audio
                result = transcriber(
                    chunk.samples, engine=self.asr_engine, language=self.language,
                    initial_prompt=self._previous_prompt[-500:],
                )
                text = str(getattr(result, "text", "") or "").strip()
                if not text:
                    raise RuntimeError("ASR returned an empty transcript.")
                self.segments.append(TranscriptSegment(
                    start_time=chunk.start_time, end_time=chunk.end_time,
                    text=text, kind=classify_transcript(text),
                    engine=str(getattr(result, "engine", "")),
                    language=getattr(result, "language", None),
                ))
                self._previous_prompt = (self._previous_prompt + " " + text).strip()[-1000:]
            except Exception:
                self.segments.append(TranscriptSegment(
                    start_time=chunk.start_time, end_time=chunk.end_time,
                    text="", kind="unclear",
                ))

    def _consent_is_active(self):
        if self.consent_check is None:
            return True
        try:
            return self.consent_check() is True
        except Exception:
            return False

    def _discard_pending_chunks(self):
        capture = self.capture
        if capture is None:
            return
        while True:
            try:
                chunk = capture.get_chunk(timeout=0)
            except Exception:
                break
            if chunk is None:
                break
        self.capture = None

    def finalize(self, end_evidence, *, output_dir=None):
        # Recheck consent while the workflow is still in a monitoring state:
        # confirm_class_ended transitions it to CLASS_ENDED, where revocation
        # is intentionally no longer accepted by the state machine.
        if self.workflow.audio_capture_authorized and not self._consent_is_active():
            self.stop_capture()
            self._discard_pending_chunks()
            self.workflow.revoke_audio_capture(
                "Provider permission or user opt-in was withdrawn before finalization; "
                "capture stopped and all unprocessed audio chunks were discarded."
            )
        if not self.workflow.confirm_class_ended(end_evidence):
            return None
        self.stop_capture()
        if self.capture is not None:
            self.drain_pending()
        self.workflow.begin_notes_processing()
        notes = build_study_notes(
            self.workflow, self.segments,
            audio_capture_used=self.capture_started,
        )
        root = Path(output_dir) if output_dir else self._default_output_dir()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        basename = f"{_safe_slug(self.workflow.course_name)}-{_safe_slug(self.workflow.class_title)}-{stamp}"
        markdown_path = save_notes_markdown(notes, root / f"{basename}.md")
        self.workflow.mark_notes_generated("Structured transcript notes saved locally.")
        pdf_path = save_notes_pdf(notes, root / f"{basename}.pdf")
        self.workflow.mark_pdf_generated(str(pdf_path.name))
        return {"notes": notes, "markdown_path": markdown_path, "pdf_path": pdf_path}

    @staticmethod
    def _default_output_dir():
        local = os.environ.get("LOCALAPPDATA")
        root = Path(local) / "ViceAI" if local else Path.home() / ".viceai"
        return root / "GFG Notes"
