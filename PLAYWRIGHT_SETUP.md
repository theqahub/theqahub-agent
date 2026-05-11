**Playwright Setup**

Playwright es solo el primer driver disponible dentro del Browser Discovery Engine.
El core de discovery ya esta desacoplado para soportar otros motores en el futuro.

Instala la dependencia Python:

```bash
pip install -r requirements.txt
```

Instala el navegador usado por la Fase 2:

```bash
playwright install chromium
```

Si `playwright` no esta en el PATH, puedes usar:

```bash
python3 -m playwright install chromium
```

Runner de ejemplo:

```bash
python3 run_discovery.py https://theqahub.es --json
```
