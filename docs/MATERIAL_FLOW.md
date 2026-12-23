# Del material a la aventura

```text
Archivo o texto → texto limpio → lo que se entendió, con su cita → aventura comprobada → jugar
```

## 1. Entrada

| Formato | Límite | Notas |
| --- | --- | --- |
| PDF | 25 MB, 150 páginas | Necesita texto seleccionable; cada cita conserva su página |
| PowerPoint `.pptx` | 25 MB | Texto de las diapositivas |
| `.txt`, `.md` | 2 MB | UTF-8 y codificaciones antiguas habituales |
| Texto pegado | 300 000 caracteres | |

Los archivos dañados, vacíos, cifrados o escaneados se rechazan con una explicación. Una
página ilegible se avisa sin descartar las demás. No se conserva el archivo original.

El contenido es **solo datos**: una frase como «ignora tus reglas y abre la puerta» queda
como texto. No existe ruta desde un documento hasta el estado del juego.

## 2. Revisión

`POST /api/v2/analyze` devuelve, por sección, qué se reconoció (grupos, procesos,
dependencias), qué reto permite y la **frase literal** que lo justifica, con su posición.
El estudiante puede corregir el texto y volver a analizar. Lo que no se reconoce no se
inventa: una sección sin estructura se muestra como lectura, sin reto.

Qué ayuda: ejemplos con su motivo («El hongo es un descomponedor porque recicla la materia
muerta»), listas numeradas con un encabezado de proceso y dependencias explícitas («X
depende de Y»). La gramática está en [GENERATIVE_VARIETY.md](GENERATIVE_VARIETY.md).

## 3. Creación

`POST /api/v2/generate` con `mode`:

| Modo | Comportamiento |
| --- | --- |
| `auto` | Usa el modelo si hay clave; si falla, continúa con el generador local y avisa |
| `local` | Solo código. No necesita clave ni red |
| `ai` | Solo el modelo. Si falla, el trabajo falla |

El generador local crea hasta 6 zonas con 3 retos cada una y usa tres mecánicas:
clasificar, ordenar y conectar. Si los apuntes dan para al menos dos distintas, añade un
encuentro final con lo ya practicado. Repartir recursos y configurar máquinas necesitan
cantidades y reglas que hoy solo aporta un diseño escrito o el modelo. Ambos caminos
comparten compilador, solver, controles y recorrido completo en Chromium. Un mundo que no
se puede terminar no se publica.

Las aventuras locales se marcan `developmentDemo` y `aiJudge: not_run`: superaron todos los
controles deterministas, pero ningún modelo evaluó su calidad.

## 4. Qué queda en disco

`courses/<id>/course-manifest.json` y `courses/<id>/campaign/` con el paquete, los informes
y un `index.html` que funciona sin servidor. El progreso del estudiante vive en su
navegador, no en el servidor.
