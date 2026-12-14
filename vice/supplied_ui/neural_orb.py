"""
High-precision 4-state Neural Orb widget for PySide6 (Qt6 + OpenGL 3.3 Core).

States:
  - OrbState.IDLE:      Calm resting sphere with subtle organic breathing.
  - OrbState.LISTENING: Slight expansion with responsive surface ripples synced to mic FFT.
  - OrbState.THINKING:  High-velocity swirling plasma gradients, orbiting nodes & morphing blobs.
  - OrbState.SPEAKING:  Rhythmic harmonic wave expansions & glowing core pulses driven by TTS amplitude.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Tuple

import numpy as np
from OpenGL import GL
from PySide6.QtCore import QElapsedTimer, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QPainter, QRadialGradient, QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget


class OrbState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


@dataclass(frozen=True)
class StatePreset:
    scale: float
    breath_rate: float
    breath_depth: float
    turbulence: float
    swirl_speed: float
    blob_morph: float
    orbit_speed: float
    orbit_spread: float
    harmonic_ripple: float
    core_glow: float
    ring_opacity: float
    primary: Tuple[float, float, float]
    secondary: Tuple[float, float, float]
    accent: Tuple[float, float, float]


STATE_PRESETS: dict[OrbState, StatePreset] = {
    OrbState.IDLE: StatePreset(
        scale=1.00,
        breath_rate=1.35,
        breath_depth=0.020,
        turbulence=0.14,
        swirl_speed=0.30,
        blob_morph=0.03,
        orbit_speed=0.24,
        orbit_spread=0.00,
        harmonic_ripple=0.03,
        core_glow=0.72,
        ring_opacity=0.18,
        primary=(0.18, 0.44, 0.88),
        secondary=(0.36, 0.72, 0.96),
        accent=(0.56, 0.64, 0.98),
    ),
    OrbState.LISTENING: StatePreset(
        scale=1.085,
        breath_rate=2.00,
        breath_depth=0.015,
        turbulence=0.34,
        swirl_speed=0.65,
        blob_morph=0.08,
        orbit_speed=0.60,
        orbit_spread=0.42,
        harmonic_ripple=0.22,
        core_glow=0.94,
        ring_opacity=0.62,
        primary=(0.06, 0.68, 0.86),
        secondary=(0.22, 0.88, 0.94),
        accent=(0.38, 0.74, 1.00),
    ),
    OrbState.THINKING: StatePreset(
        scale=1.04,
        breath_rate=2.60,
        breath_depth=0.024,
        turbulence=0.86,
        swirl_speed=2.70,
        blob_morph=0.22,
        orbit_speed=2.35,
        orbit_spread=0.95,
        harmonic_ripple=0.14,
        core_glow=1.12,
        ring_opacity=0.78,
        primary=(0.42, 0.26, 0.92),
        secondary=(0.68, 0.34, 0.96),
        accent=(0.96, 0.64, 0.18),
    ),
    OrbState.SPEAKING: StatePreset(
        scale=1.06,
        breath_rate=1.80,
        breath_depth=0.018,
        turbulence=0.42,
        swirl_speed=1.15,
        blob_morph=0.12,
        orbit_speed=1.05,
        orbit_spread=0.58,
        harmonic_ripple=0.34,
        core_glow=1.28,
        ring_opacity=0.74,
        primary=(0.14, 0.62, 0.92),
        secondary=(0.94, 0.68, 0.24),
        accent=(0.84, 0.95, 1.00),
    ),
}

VERTEX_SHADER_SRC = """
#version 330 core
layout (location = 0) in vec2 aPos;
out vec2 vUv;

void main() {
    vUv = aPos * 0.5 + 0.5;
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FRAGMENT_SHADER_SRC = """
#version 330 core
out vec4 FragColor;
in vec2 vUv;

uniform vec2  uResolution;
uniform float uTime;
uniform float uScale;
uniform float uBreathRate;
uniform float uBreathDepth;
uniform float uTurbulence;
uniform float uSwirlSpeed;
uniform float uBlobMorph;
uniform float uOrbitSpeed;
uniform float uOrbitSpread;
uniform float uHarmonicRipple;
uniform float uCoreGlow;
uniform float uRingOpacity;

uniform float uListenWeight;
uniform float uThinkWeight;
uniform float uSpeakWeight;

uniform float uAudioRms;
uniform float uAudioBass;
uniform float uAudioMid;
uniform float uAudioTreble;
uniform float uTtsAmplitude;

uniform vec3 uPrimaryColor;
uniform vec3 uSecondaryColor;
uniform vec3 uAccentColor;
uniform vec3 uBaseBg;

// --- 3D Simplex Noise ---
vec4 permute(vec4 x) { return mod(((x * 34.0) + 1.0) * x, 289.0); }
vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }

float snoise(vec3 v) {
    const vec2 C = vec2(1.0 / 6.0, 1.0 / 3.0);
    const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
    vec3 i  = floor(v + dot(v, C.yyy));
    vec3 x0 = v - i + dot(i, C.xxx);
    vec3 g = step(x0.yzx, x0.xyz);
    vec3 l = 1.0 - g;
    vec3 i1 = min(g.xyz, l.zxy);
    vec3 i2 = max(g.xyz, l.zxy);
    vec3 x1 = x0 - i1 + C.xxx;
    vec3 x2 = x0 - i2 + C.yyy;
    vec3 x3 = x0 - D.yyy;
    i = mod(i, 289.0);
    vec4 p = permute(permute(permute(
              i.z + vec4(0.0, i1.z, i2.z, 1.0))
            + i.y + vec4(0.0, i1.y, i2.y, 1.0))
            + i.x + vec4(0.0, i1.x, i2.x, 1.0));
    float n_ = 1.0 / 7.0;
    vec3 ns = n_ * D.wyz - D.xzx;
    vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
    vec4 x_ = floor(j * ns.z);
    vec4 y_ = floor(j - 7.0 * x_);
    vec4 x = x_ * ns.x + ns.yyyy;
    vec4 y = y_ * ns.x + ns.yyyy;
    vec4 h = 1.0 - abs(x) - abs(y);
    vec4 b0 = vec4(x.xy, y.xy);
    vec4 b1 = vec4(x.zw, y.zw);
    vec4 s0 = floor(b0) * 2.0 + 1.0;
    vec4 s1 = floor(b1) * 2.0 + 1.0;
    vec4 sh = -step(h, vec4(0.0));
    vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
    vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
    vec3 p0 = vec3(a0.xy, h.x);
    vec3 p1 = vec3(a0.zw, h.y);
    vec3 p2 = vec3(a1.xy, h.z);
    vec3 p3 = vec3(a1.zw, h.w);
    vec4 norm = taylorInvSqrt(vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
    p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
    vec4 m = max(0.6 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
    m = m * m;
    return 42.0 * dot(m * m, vec4(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
}

float fbm(vec3 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; ++i) {
        v += a * snoise(p);
        p *= 2.04;
        a *= 0.5;
    }
    return v;
}

float orbRadiusOffset(vec3 dir) {
    float breath = sin(uTime * uBreathRate) * uBreathDepth;
    float azim = atan(dir.z, dir.x);
    float elev = acos(clamp(dir.y, -1.0, 1.0));

    float listenWave = uListenWeight * (
        sin(elev * 4.0 - uTime * 7.5) * uAudioBass * 0.055 +
        sin(azim * 6.0 + uTime * 9.0) * cos(elev * 3.0) * uAudioMid * 0.045 +
        snoise(dir * 5.0 + vec3(uTime * 3.2)) * uAudioTreble * 0.035
    );

    float thinkBlob = uThinkWeight * fbm(dir * 2.1 + vec3(
        sin(uTime * uSwirlSpeed * 0.6),
        cos(uTime * uSwirlSpeed * 0.5),
        uTime * 0.35
    )) * uBlobMorph * 0.45;

    float speakWave = uSpeakWeight * (
        uTtsAmplitude * 0.065 +
        sin(dir.y * 9.0 - uTime * 8.5) * uTtsAmplitude * uHarmonicRipple * 0.16
    );

    return breath + listenWave + thinkBlob + speakWave;
}

void main() {
    vec2 p = (gl_FragCoord.xy - 0.5 * uResolution) / min(uResolution.x, uResolution.y);
    float dist = length(p);
    float angle = atan(p.y, p.x);

    vec3 glowBg = uBaseBg + mix(uPrimaryColor, uSecondaryColor, 0.5) * 0.045;
    vec3 bg = mix(uBaseBg, glowBg, exp(-dist * 2.4));
    vec3 col = bg;

    float baseRadius = 0.31 * uScale;
    float pixelSize = 1.5 / min(uResolution.x, uResolution.y);

    vec2 normP = p / max(baseRadius, 0.0001);
    float r2 = dot(normP, normP);

    if (r2 < 1.38) {
        float z = sqrt(max(0.0, 1.0 - min(r2, 1.0)));
        vec3 dir = normalize(vec3(normP, z));
        float disp = orbRadiusOffset(dir);
        float effRadius = baseRadius + disp;
        float sdf = dist - effRadius;

        float c = cos(uTime * uSwirlSpeed * 0.42);
        float s = sin(uTime * uSwirlSpeed * 0.42);
        vec3 rotDir = vec3(dir.x * c - dir.z * s, dir.y, dir.x * s + dir.z * c);

        vec3 warpOffset = vec3(
            fbm(rotDir * 1.45 + vec3(0.0, uTime * uSwirlSpeed * 0.25, 0.0)),
            fbm(rotDir * 1.45 + vec3(3.1, -uTime * uSwirlSpeed * 0.22, 1.7)),
            fbm(rotDir * 1.45 + vec3(-2.4, 0.8, uTime * uSwirlSpeed * 0.28))
        );
        float ribbonField = fbm(rotDir * 1.7 + warpOffset * (1.25 + uThinkWeight * 0.65));
        float secondaryField = fbm(rotDir * 2.4 - warpOffset * 0.9 + vec3(uTime * 0.16));

        float silkSmooth = smoothstep(-0.45, 0.55, ribbonField);
        float causticLine = pow(clamp(1.0 - abs(ribbonField - secondaryField * 0.65) * (1.8 + 0.35 * 2.6), 0.0, 1.0), 2.4 + 0.35 * 2.4);

        float ndotv = clamp(dir.z, 0.0, 1.0);
        float fresnel = pow(1.0 - ndotv, 2.8);
        vec3 deepInterior = mix(uPrimaryColor * 0.22, vec3(0.03, 0.045, 0.095), 0.72);
        vec3 ribbonCol = mix(uPrimaryColor, uSecondaryColor, silkSmooth);
        float interiorMask = mix(0.32, 0.88, 1.0 - 0.72 * pow(ndotv, 1.15));
        vec3 plasma = mix(deepInterior, ribbonCol, clamp(interiorMask + silkSmooth * 0.35, 0.0, 1.0));
        plasma += mix(uSecondaryColor, uAccentColor, 0.55) * causticLine * (0.45 + uThinkWeight * 0.72 + uAudioMid * 0.42 + uTtsAmplitude * 0.52);

        vec3 irid = 0.5 + 0.5 * cos(6.28318 * (fresnel * 1.25 + ribbonField * 0.35 + uTime * 0.06 + vec3(0.0, 0.33, 0.67)));
        vec3 rimTint = mix(uSecondaryColor, irid, 0.85 * 0.62);
        vec3 orbColor = plasma * (0.82 + pow(ndotv, 1.8) * 0.28)
                      + rimTint * fresnel * (0.85 + uCoreGlow * 0.35 + uAudioRms * 0.75 + uTtsAmplitude * 0.6);

        vec3 lightDir = normalize(vec3(0.55, 0.72, 0.48));
        vec3 halfVec = normalize(lightDir + vec3(0.0, 0.0, 1.0));
        float spec = pow(max(dot(dir, halfVec), 0.0), 64.0);
        orbColor += vec3(0.95, 0.98, 1.0) * spec * 0.48;

        float mask = 1.0 - smoothstep(-pixelSize, pixelSize, sdf);
        col = mix(col, orbColor, mask);
    }

    for (int i = 0; i < 18; ++i) {
        float fi = float(i);
        float speed = (0.7 + mod(fi * 0.37, 0.6)) * (0.35 + uOrbitSpeed);
        float phase = fi * 0.34906 + uTime * speed;
        float orbitR = baseRadius * (1.16 + 0.14 * sin(fi * 1.7 + uTime) * uOrbitSpread + uAudioBass * 0.12);
        vec2 nodePos = vec2(
            cos(phase) * orbitR,
            sin(phase) * orbitR * (0.48 + 0.38 * sin(fi * 1.1))
        );
        float dNode = length(p - nodePos);
        float nodeSize = 0.0065 + uThinkWeight * 0.004 + uTtsAmplitude * 0.003;
        float nodeGlow = exp(-dNode / max(nodeSize, 0.001));
        vec3 nodeCol = mix(uSecondaryColor, uAccentColor, mod(fi, 2.0));
        col += nodeCol * nodeGlow * (0.28 + uThinkWeight * 0.65 + uListenWeight * 0.35);
    }

    float listenWave = sin(angle * 8.0 + uTime * 4.5) * uAudioBass * 0.025
                     + cos(angle * 16.0 - uTime * 7.0) * uAudioMid * 0.018;
    float haloRadius = baseRadius * (1.28 + uSpeakWeight * uTtsAmplitude * 0.18) + uListenWeight * listenWave;
    float haloBand = exp(-pow((dist - haloRadius) * 42.0, 2.0));
    col += mix(uPrimaryColor, uAccentColor, 0.5) * haloBand * uRingOpacity * (0.45 + uAudioRms * 0.8 + uTtsAmplitude * 0.9);

    col = col / (1.0 + col * 0.18);
    float edgeFade = 1.0 - smoothstep(0.42, 0.50, dist);
    FragColor = vec4(mix(uBaseBg, col, edgeFade), 1.0);
}
"""


def _damp(current: float, target: float, lam: float, dt: float) -> float:
    dt = max(0.0, min(dt, 0.25))
    return current + (target - current) * (1.0 - math.exp(-lam * dt))


class NeuralOrbWidget(QOpenGLWidget):
    """Smooth 4-state OpenGL Neural Orb widget for PySide6 applications."""

    stateChanged = Signal(str)
    clicked = Signal()

    def __init__(self, parent=None) -> None:
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        fmt.setSamples(4)
        QSurfaceFormat.setDefaultFormat(fmt)

        super().__init__(parent)
        self.setMinimumSize(168, 168)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._target_state: OrbState = OrbState.IDLE
        self._shader_program: int | None = None
        self._vao: int | None = None
        self._vbo: int | None = None
        self._gl_ready: bool = False

        preset = STATE_PRESETS[OrbState.IDLE]
        self._scale = preset.scale
        self._breath_rate = preset.breath_rate
        self._breath_depth = preset.breath_depth
        self._turbulence = preset.turbulence
        self._swirl_speed = preset.swirl_speed
        self._blob_morph = preset.blob_morph
        self._orbit_speed = preset.orbit_speed
        self._orbit_spread = preset.orbit_spread
        self._harmonic_ripple = preset.harmonic_ripple
        self._core_glow = preset.core_glow
        self._ring_opacity = preset.ring_opacity
        self._listen_w = 0.0
        self._think_w = 0.0
        self._speak_w = 0.0

        self._primary = list(preset.primary)
        self._secondary = list(preset.secondary)
        self._accent = list(preset.accent)
        self._base_bg = [0.035, 0.047, 0.071]
        self._theme_primary: list[float] | None = None
        self._theme_secondary: list[float] | None = None
        self._sync_orb_with_theme = True

        self._target_rms = 0.0
        self._target_bass = 0.0
        self._target_mid = 0.0
        self._target_treble = 0.0
        self._target_tts = 0.0

        self._rms = 0.0
        self._bass = 0.0
        self._mid = 0.0
        self._treble = 0.0
        self._tts = 0.0

        self._elapsed = 0.0
        self._clock = QElapsedTimer()
        self._clock.start()
        self._last_ns = self._clock.nsecsElapsed()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(17)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def set_compact(self, compact: bool) -> None:
        target = 168 if compact else 320
        self.setFixedSize(target, target)
        self.update()

    def set_orb_state(self, state: OrbState | str) -> None:
        self.set_state(state)

    @Slot(str)
    def set_state(self, state: OrbState | str) -> None:
        resolved = OrbState(state) if isinstance(state, str) else state
        if resolved != self._target_state:
            self._target_state = resolved
            self.stateChanged.emit(resolved.value)

    @Slot(float, float, float, float)
    def set_audio_levels(self, rms: float, bass: float, mid: float, treble: float) -> None:
        self._target_rms = max(0.0, min(1.0, rms))
        self._target_bass = max(0.0, min(1.0, bass))
        self._target_mid = max(0.0, min(1.0, mid))
        self._target_treble = max(0.0, min(1.0, treble))

    @Slot(float)
    def set_tts_amplitude(self, amplitude: float) -> None:
        self._target_tts = max(0.0, min(1.0, amplitude))

    def set_theme_colors(
        self,
        bg_rgb: Tuple[float, float, float],
        primary_rgb: Tuple[float, float, float],
        secondary_rgb: Tuple[float, float, float],
        sync_orb: bool = True,
    ) -> None:
        self._base_bg = list(bg_rgb)
        self._theme_primary = list(primary_rgb)
        self._theme_secondary = list(secondary_rgb)
        self._sync_orb_with_theme = sync_orb
        self.update()

    def _tick(self) -> None:
        now_ns = self._clock.nsecsElapsed()
        dt = max(0.001, min((now_ns - self._last_ns) / 1e9, 0.1))
        self._last_ns = now_ns
        self._elapsed += dt

        preset = STATE_PRESETS[self._target_state]
        lam = 8.5 if self._target_state == OrbState.LISTENING else 5.2

        self._rms = _damp(self._rms, self._target_rms, 18.0 if self._target_rms > self._rms else 9.0, dt)
        self._bass = _damp(self._bass, self._target_bass, 16.0, dt)
        self._mid = _damp(self._mid, self._target_mid, 16.0, dt)
        self._treble = _damp(self._treble, self._target_treble, 16.0, dt)
        self._tts = _damp(self._tts, self._target_tts, 18.0 if self._target_tts > self._tts else 9.0, dt)

        boost = (
            self._rms * 0.085
            if self._target_state == OrbState.LISTENING
            else self._tts * 0.095
            if self._target_state == OrbState.SPEAKING
            else 0.0
        )

        self._scale = _damp(self._scale, preset.scale + boost, lam, dt)
        self._breath_rate = _damp(self._breath_rate, preset.breath_rate, lam, dt)
        self._breath_depth = _damp(self._breath_depth, preset.breath_depth, lam, dt)
        self._turbulence = _damp(self._turbulence, preset.turbulence, lam, dt)
        self._swirl_speed = _damp(self._swirl_speed, preset.swirl_speed, lam, dt)
        self._blob_morph = _damp(self._blob_morph, preset.blob_morph, lam, dt)
        self._orbit_speed = _damp(self._orbit_speed, preset.orbit_speed, lam, dt)
        self._orbit_spread = _damp(self._orbit_spread, preset.orbit_spread, lam, dt)
        self._harmonic_ripple = _damp(self._harmonic_ripple, preset.harmonic_ripple, lam, dt)
        self._core_glow = _damp(self._core_glow, preset.core_glow, lam, dt)
        self._ring_opacity = _damp(self._ring_opacity, preset.ring_opacity, lam, dt)

        self._listen_w = _damp(self._listen_w, 1.0 if self._target_state == OrbState.LISTENING else 0.0, lam, dt)
        self._think_w = _damp(self._think_w, 1.0 if self._target_state == OrbState.THINKING else 0.0, lam, dt)
        self._speak_w = _damp(self._speak_w, 1.0 if self._target_state == OrbState.SPEAKING else 0.0, lam, dt)

        target_p, target_s, target_a = preset.primary, preset.secondary, preset.accent
        if self._sync_orb_with_theme and self._theme_primary and self._theme_secondary:
            tp = self._theme_primary
            ts = self._theme_secondary
            pearl = (0.88, 0.95, 1.0)
            mix = lambda c1, c2, t: (
                c1[0] + (c2[0] - c1[0]) * t,
                c1[1] + (c2[1] - c1[1]) * t,
                c1[2] + (c2[2] - c1[2]) * t,
            )
            if self._target_state == OrbState.IDLE:
                target_p = mix(tp, ts, 0.25)
                target_s = mix(tp, pearl, 0.35)
                target_a = mix(ts, pearl, 0.42)
            elif self._target_state == OrbState.LISTENING:
                target_p = tuple(tp)
                target_s = mix(tp, pearl, 0.48)
                target_a = mix(ts, pearl, 0.35)
            elif self._target_state == OrbState.THINKING:
                target_p = tuple(ts)
                target_s = mix(ts, tp, 0.45)
                target_a = mix(tp, (1.0, 0.72, 0.28), 0.38)
            elif self._target_state == OrbState.SPEAKING:
                target_p = mix(tp, ts, 0.30)
                target_s = mix(ts, (1.0, 0.78, 0.38), 0.32)
                target_a = pearl

        for idx in range(3):
            self._primary[idx] = _damp(self._primary[idx], target_p[idx], lam, dt)
            self._secondary[idx] = _damp(self._secondary[idx], target_s[idx], lam, dt)
            self._accent[idx] = _damp(self._accent[idx], target_a[idx], lam, dt)

        self.update()

    def initializeGL(self) -> None:
        try:
            vs = GL.glCreateShader(GL.GL_VERTEX_SHADER)
            GL.glShaderSource(vs, VERTEX_SHADER_SRC)
            GL.glCompileShader(vs)

            fs = GL.glCreateShader(GL.GL_FRAGMENT_SHADER)
            GL.glShaderSource(fs, FRAGMENT_SHADER_SRC)
            GL.glCompileShader(fs)

            prog = GL.glCreateProgram()
            GL.glAttachShader(prog, vs)
            GL.glAttachShader(prog, fs)
            GL.glLinkProgram(prog)
            GL.glDeleteShader(vs)
            GL.glDeleteShader(fs)

            quad = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype=np.float32)
            vao = GL.glGenVertexArrays(1)
            vbo = GL.glGenBuffers(1)

            GL.glBindVertexArray(vao)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, quad.nbytes, quad, GL.GL_STATIC_DRAW)
            GL.glEnableVertexAttribArray(0)
            GL.glVertexAttribPointer(0, 2, GL.GL_FLOAT, GL.GL_FALSE, 0, None)
            GL.glBindVertexArray(0)

            self._shader_program = prog
            self._vao = vao
            self._vbo = vbo
            self._gl_ready = True
        except Exception:
            self._gl_ready = False

    def paintGL(self) -> None:
        if not self._gl_ready or self._shader_program is None:
            self._paint_fallback()
            return

        dpr = self.devicePixelRatioF()
        w = max(1.0, self.width() * dpr)
        h = max(1.0, self.height() * dpr)
        GL.glViewport(0, 0, int(w), int(h))
        GL.glClearColor(self._base_bg[0], self._base_bg[1], self._base_bg[2], 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)

        prog = self._shader_program
        GL.glUseProgram(prog)

        def u1f(name: str, val: float) -> None:
            loc = GL.glGetUniformLocation(prog, name)
            if loc != -1:
                GL.glUniform1f(loc, float(val))

        def u2f(name: str, x: float, y: float) -> None:
            loc = GL.glGetUniformLocation(prog, name)
            if loc != -1:
                GL.glUniform2f(loc, float(x), float(y))

        def u3f(name: str, rgb: list[float]) -> None:
            loc = GL.glGetUniformLocation(prog, name)
            if loc != -1:
                GL.glUniform3f(loc, float(rgb[0]), float(rgb[1]), float(rgb[2]))

        u2f("uResolution", w, h)
        u1f("uTime", self._elapsed)
        u1f("uScale", self._scale)
        u1f("uBreathRate", self._breath_rate)
        u1f("uBreathDepth", self._breath_depth)
        u1f("uTurbulence", self._turbulence)
        u1f("uSwirlSpeed", self._swirl_speed)
        u1f("uBlobMorph", self._blob_morph)
        u1f("uOrbitSpeed", self._orbit_speed)
        u1f("uOrbitSpread", self._orbit_spread)
        u1f("uHarmonicRipple", self._harmonic_ripple)
        u1f("uCoreGlow", self._core_glow)
        u1f("uRingOpacity", self._ring_opacity)
        u1f("uListenWeight", self._listen_w)
        u1f("uThinkWeight", self._think_w)
        u1f("uSpeakWeight", self._speak_w)
        u1f("uAudioRms", self._rms)
        u1f("uAudioBass", self._bass)
        u1f("uAudioMid", self._mid)
        u1f("uAudioTreble", self._treble)
        u1f("uTtsAmplitude", self._tts)
        u3f("uPrimaryColor", self._primary)
        u3f("uSecondaryColor", self._secondary)
        u3f("uAccentColor", self._accent)
        u3f("uBaseBg", self._base_bg)

        GL.glBindVertexArray(self._vao)
        GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
        GL.glBindVertexArray(0)

    def _paint_fallback(self) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg_c = QColor.fromRgbF(self._base_bg[0], self._base_bg[1], self._base_bg[2])
        painter.fillRect(self.rect(), bg_c)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = min(self.width(), self.height()) * 0.28 * self._scale
        grad = QRadialGradient(cx, cy, radius)
        c1 = QColor.fromRgbF(*self._secondary, 0.95)
        c2 = QColor.fromRgbF(*self._primary, 0.75)
        grad.setColorAt(0.0, c1)
        grad.setColorAt(0.7, c2)
        grad.setColorAt(1.0, QColor(bg_c.red(), bg_c.green(), bg_c.blue(), 0))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(int(cx - radius), int(cy - radius), int(radius * 2), int(radius * 2))
        painter.end()
