# MindCrafted 2.0

MindCrafted convierte tus apuntes en una aventura que se resuelve pensando. Subes un PDF,
una presentación o un texto, revisas qué entendió y con qué frase lo justifica, y juegas un
mundo donde los retos usan esas ideas: clasificar casos, ordenar un proceso o conectar
dependencias.

Funciona sin inteligencia artificial, sin cuentas y sin conexión. Con una clave de un
proveedor, un modelo puede diseñar la aventura y usar además el reparto de recursos y la
configuración de máquinas. En ambos casos el código comprueba que se pueda terminar antes
de publicarla.

## Empezar

Necesitas Python 3.11 o posterior y Node.js 22 o posterior.

```bash
python -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
```

```bash
.venv/bin/python -m playwright install chromium
```

```bash
./start.sh
```

Abre <http://127.0.0.1:8000/>. Chromium es obligatorio: cada aventura se juega entera en un
navegador real antes de publicarse. Si el sistema ya tiene `chromium`, se usa ese.

## Probarlo en un minuto

En el estudio, elige la aventura de ejemplo, o abre <http://127.0.0.1:8000/play?demo=1>.
*El bosque que olvidó crecer* recorre cuatro zonas con nueve retos, encuentro final y
epílogo. La guía para presentarla está en [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md).

Se juega con flechas o WASD, **E** para interactuar, **H** pista, **Z** deshacer, **R**
reiniciar el reto y **Esc** pausa. En móvil aparecen controles táctiles. El avance se guarda solo.

## Usar un modelo de IA (opcional)

```bash
cp .env.example .env
```

Rellena `API_KEY` en `.env` y reinicia. También puedes escribir una clave en el estudio
para una sola sesión; no se guarda. Si el proveedor falla, la aventura se crea con el
generador local y se avisa.

La comprobación con un modelo real es un comando aparte:

```bash
.venv/bin/python -m mindcrafted.generator.real_gate --runs 3
```

Genera campañas independientes, aplica todos los controles y deja un informe en
`output/real-gate/`. Sin clave responde `BLOCKED_EXTERNAL`. **A día de hoy ninguna campaña
ha sido aprobada por un modelo real.**

## Comprobar el proyecto

```bash
.venv/bin/python -m pytest -q
```

```bash
.venv/bin/python -m mindcrafted.generator.demo_campaign --output output/bosque
```

El segundo comando reconstruye la demo desde sus apuntes, la juega entera y exporta un
`index.html` que funciona sin servidor.

## Dónde está cada cosa

| Carpeta | Contenido |
| --- | --- |
| `mindcrafted/server.py`, `static/` | API y estudio |
| `mindcrafted/engine/world/` | Motor del mundo: reglas, dibujo, guardado, personajes |
| `mindcrafted/generator/` | Análisis de apuntes, compilador, solver, controles y agente |
| `mindcrafted/demo/` | Apuntes y paquete de la aventura de ejemplo |
| `tests/` | Pruebas unitarias, de integración, de daño aleatorio y de navegador |

Documentación: [estado del proyecto](docs/PROJECT_COMPLETION_STATUS.md) ·
[del material a la aventura](docs/MATERIAL_FLOW.md) · [motor](docs/WORLD_V2.md) ·
[variedad](docs/GENERATIVE_VARIETY.md) · [encuentros finales](docs/MULTIPHASE_BOSSES.md) ·
[personajes](docs/DYNAMIC_NPCS.md) · [dificultad](docs/ADAPTIVE_DIFFICULTY.md) ·
[agente](docs/AGENT_API.md) y [planificador](docs/AI_PLANNER.md) ·
[informe de pruebas](docs/FINAL_TEST_REPORT.md)

## Publicarlo en una red

MindCrafted está pensado para un equipo o una red de confianza: **no tiene cuentas ni
control de acceso**. Para usarlo en un aula, `BIND_HOST=0.0.0.0` lo abre a la red local y
cualquiera en ella puede crear y borrar aventuras. Para Internet hace falta un proxy con
HTTPS y autenticación, un único proceso de Uvicorn (los trabajos viven en su memoria) y un
volumen persistente en `MINDCRAFTED_HOME`. Define `MINDCRAFTED_CORS_ORIGINS` con tu dominio.

Si pruebas la aplicación en una copia de desarrollo, usa otra carpeta en `MINDCRAFTED_HOME`
para no modificar el `courses.json` versionado.

## Licencia

Consulta [LICENSE](LICENSE).
