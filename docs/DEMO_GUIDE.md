# Guía de la demostración

*El bosque que olvidó crecer* es una campaña escrita para el proyecto a partir de
`mindcrafted/demo/apuntes.md`. Cuatro zonas y nueve retos; calcula unos 15 minutos (estimado, sin medir con estudiantes). No necesita clave
ni conexión.

## Antes de presentar

```bash
./start.sh
```

1. Abre <http://127.0.0.1:8000/play?demo=1>. Si hay una partida anterior, elige
   *Nueva partida* y confirma.
2. Ten a mano `mindcrafted/demo/apuntes.md` para mostrar de dónde sale cada regla.
3. Plan B sin servidor: exporta la aventura y abre `output/bosque/index.html`.

```bash
.venv/bin/python -m mindcrafted.generator.demo_campaign --output output/bosque
```

## Recorrido

| Zona | Qué mostrar | Solución |
| --- | --- | --- |
| **El claro quemado** — Las fichas de Nilo | Se clasifica por la razón, no por el aspecto. Falla a propósito: pon la Drosera en Consumidores y comprueba. El mundo señala el error y no se pierde lo colocado | Productores: Encina, Drosera · Consumidores: Ciervo, Pulgón · Descomponedores: Moho, Seta |
| El sendero quemado | Hay dos caminos válidos | Protección del suelo → Siembra **o** Plantación → Primer riego → Arbustos → Árboles |
| **La casa del guardabosques** — El mapa de Iris | Conexiones con dirección | Zorro → Conejo → Hierba → Luz del sol |
| La vitrina rota | El mismo concepto con casos nuevos | Productores: Alga, Helecho · Consumidores: Búho, Coral · Descomponedores: Bacteria, Yesquero |
| Los depósitos de Bruno | Capacidad y calidad del agua a la vez | Vivero → Manantial · Semillero → Aljibe · Robledal y Pinar → Laguna |
| **La cueva de los disfraces** | **La dificultad se adaptó** a lo hecho antes: 3, 4 o 6 fichas | Productores: Drosera, Helecho · Consumidores: Coral, Pulgón · Descomponedores: Seta, Bacteria |
| **La noche de la sequía** — El plan de la sequía | Encuentro final, fase 1. La elección tiene consecuencias | Alerta → Embalse → Canal **o** Goteo → Reparto → Humedad |
| La última reserva | Fase 2. Con *Goteo* el Manantial admite 5 riegos; con *Canal*, 4 | Orquídeas → Aljibe · Musgos y Helechos → Manantial · Encinar → Laguna |
| El primer búho | Fase 3 | Búho → Ardilla → Encina → Luz del sol |

Al terminar, el epílogo resume lo hecho y lo aprendido.

## Qué enseñar en cada momento

- **La cita.** En el cuaderno, abre «Leer en los apuntes» bajo cualquier regla.
- **Recuperación.** Un error no reinicia nada. **Z** deshace y **R** reinicia solo el reto.
- **Pistas graduales.** La primera pulsación de **H** da la idea; no la solución.
- **Guardado.** Recarga la página a mitad de un reto: sigue en el mismo punto.
- **Adaptación.** Jugar sin errores lleva a 6 fichas en la cueva; con errores y pistas, a 3.
  Se decide al entrar y no cambia durante el reto.
- **Consecuencias.** La zona recupera el color, se abre el paso y los personajes reaccionan.
- **Material propio.** En el estudio, pega unos apuntes, revisa las citas y crea la
  aventura: con tres secciones cortas tardó unos 9 segundos.

## Preguntas probables

**¿Dónde está la IA?** Esta campaña es de autoría propia y no usa ninguna. La IA puede
diseñar campañas mediante el agente; el código decide si se publican. Esa vía está probada
con respuestas simuladas y pendiente de una clave real.

**¿Cómo se sabe que se puede terminar?** Un solver encuentra la solución de cada reto y un
navegador juega la campaña entera antes de guardarla.

**¿Se puede ganar al azar?** Muy difícilmente: colocar todo al azar acierta menos del 3 % de
las veces en el reto más fácil de la demo, y se comprueba con 256 intentos por reto.

## Si algo falla

| Síntoma | Solución |
| --- | --- |
| El puerto 8000 está ocupado | `PORT=8010 ./start.sh` |
| La partida empieza avanzada | *Nueva partida* en el menú, o una ventana privada |
| No suena | El navegador activa el sonido tras la primera tecla |
