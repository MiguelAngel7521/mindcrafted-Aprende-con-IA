# Informe final de pruebas

22 de diciembre de 2026. Ejecutado en local, en Linux con Python 3.14, Node 26 y Chromium, y
repetido en GitHub Actions con Python 3.11 y Node 22.

## Resultado

| Comprobación | Resultado |
| --- | --- |
| `python -m pytest -q` | **788 superadas, 0 fallidas, en 233 s** |
| `python -m compileall mindcrafted` | Sin errores |
| `node --check` en los 35 archivos JavaScript | Sin errores |
| `git diff --check` | Sin errores |
| [Integración continua](https://github.com/MiguelAngel7521/mindcrafted-Aprende-con-IA/actions/runs/51222566207) sobre `0ec2b85` | Superada: 788 pruebas, campañas y reconstrucción de la demo |
| Reconstruir la demo desde sus apuntes | Paquete idéntico byte a byte |
| Campaña con encuentro final (`world_tools check --boss-demo 3`) | Superada: 377 pasos, recarga, móvil y recuperación |
| Arranque con `./start.sh` y otra carpeta de datos | Estudio, demo, arte y fuentes responden 200 |
| Búsqueda de claves en los archivos del proyecto | Ninguna |
| Apuntes y documentos originales, `courses.json` | Sin cambios |
| Campaña aprobada por un modelo real | **BLOCKED_EXTERNAL**: no hay clave |

## Qué se juega de verdad en un navegador

`tests/test_demo_campaign.py` recorre la aventura completa por teclado, con la aplicación
real y dos perfiles:

| | Sin errores | Con errores y pistas |
| --- | --- | --- |
| Dificultad asignada en la cueva | HARD, 6 fichas | EASY, 3 fichas |
| Recarga a mitad de un reto | Mismo punto | Conserva 2 errores, 2 pistas y 1 reinicio |
| Encuentro final y epílogo | Completado | Completado |
| Recarga tras terminar | Sin duplicar XP ni aprendizaje | Igual |
| Partida nueva | Empieza de cero | Igual |

También se prueban el menú, la pausa, el juego solo con toques en un móvil de 390 px y el
arranque con guardados dañados. En todo momento hay un único canvas, visible y sin nada
encima, vigilado por el mismo detector que usa el control de calidad.

## Seguridad y resistencia

| Prueba | Alcance |
| --- | --- |
| Guardados dañados al azar | 1500 con semilla fija, todos intentando declarar la victoria: ninguno concede progreso ni XP |
| Registros de aprendizaje dañados | 400 con semilla fija: siempre quedan probabilidades válidas |
| Errores del proveedor | 8 códigos de error y un fallo de red que repiten la clave: nunca llega a la página. 5 respuestas ilegibles y un tiempo agotado, controlados |
| Direcciones inseguras | 10 rechazadas: HTTP público, metadatos de nube, credenciales en la URL |
| Rutas fuera de carpeta | 7 identificadores por 3 operaciones, incluido el borrado |
| Código dinámico | El motor del mundo y el estudio no usan `eval`, `new Function`, `innerHTML` ni `iframe` |
| Instrucciones dentro de los apuntes | Se tratan como texto |

## Rendimiento medido

En el equipo de desarrollo, con la aplicación real:

| Medida | Valor |
| --- | --- |
| Arranque del servidor | 0,3 s |
| Carga de la demo | 0,13 s, 412 KB |
| Tiempo por fotograma (mediana y percentil 95) | 16,7 ms: 60 por segundo |
| Memoria de JavaScript | 10 MB |
| Crear una aventura local de 3 zonas, con todos sus controles | 8,8 s |

La medida «móvil» usa el tamaño de un teléfono en el mismo equipo. No se ha medido en un
teléfono real.

## Fallos encontrados y corregidos en esta fase

| Fallo | Corrección |
| --- | --- |
| El error del proveedor se mostraba tal cual y podía contener datos sensibles | Solo se muestra una explicación por categoría |
| Se podía enviar una clave por HTTP sin cifrar a Internet | Fuera de la red local se exige HTTPS |
| Un registro de aprendizaje dañado producía más aciertos que intentos | Los registros incoherentes se descartan |
| El minimapa insertaba HTML como texto | Se construye con elementos |
| Con otra carpeta de datos no se cargaban arte ni fuentes | Se sirven desde el programa |
| Un `.env` formado solo por comentarios hacía que `start.sh` imprimiera el entorno | El script lee solo dirección y puerto |

## Qué no demuestran estas pruebas

- Que un modelo real genere campañas aprobables, ni con qué frecuencia.
- Que un estudiante aprenda más. No se ha probado con estudiantes.
- La duración de la demo con personas: los 15 minutos de la guía son una estimación.
- Accesibilidad con lector de pantalla. Se comprueban foco, tamaño de botones y teclado.
