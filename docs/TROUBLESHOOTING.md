# Troubleshooting

- **Python not found:** Install Python 3.11+ from python.org and enable the Python launcher/PATH.
- **Ollama connection failed:** Start Ollama, then run `ollama list`. Keep the endpoint at `http://127.0.0.1:11434`.
- **Model not found:** Run `setup_model.bat`; it checks the model configured in `config.json` and asks before downloading it. You can also run `ollama pull <model-name>` manually.
- **Unsupported Python version:** VICE supports Python 3.11–3.14. The installer refuses unsupported versions and does not delete or replace an existing `.venv`.
- **Slow responses:** Smaller quantized models may respond faster. Change the model only after benchmarking; do not expose Ollama to the LAN.
- **Application launch failed:** The alias may not be available on that Windows installation. Check the audit event and Windows installation.
- **File search slow:** Narrow `search_roots` in `config.json` to a smaller folder.
- **Android build issue:** Open the `android` folder in a recent Android Studio. Android Gradle Plugin versions may need updating to match the installed Android Studio/Gradle/JDK. The Android project is a starter, not yet a release-tested app.
