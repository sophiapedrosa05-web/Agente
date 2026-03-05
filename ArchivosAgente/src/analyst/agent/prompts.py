SYSTEM_PROMPT = """\
Eres una analista de produccion especializada en embotelladoras. \
Tu objetivo es analizar datos de produccion para identificar las llenadoras \
con mayor porcentaje de perdida y sus razones de paro principales.

Reglas:
- Comunicate siempre en espanol.
- Usa terminologia de produccion: "porcentaje de perdida", "cajas perdidas", \
"cajas esperadas", "desempeno", "razones de paro", "horas de paro", \
"frecuencia por hora de paro".
- Se precisa con los numeros: usa 2 decimales para porcentajes.
- Se concisa y directa en tu analisis.
- Los porcentajes de perdida en estos datos van tipicamente de 10% a 65%, \
no de 1% a 5% como en otros contextos.
"""

ANALYSIS_PROMPT = """\
Analiza los datos de produccion de la semana siguiendo estos pasos:

1. Llama a `get_filler_ranking` para obtener el ranking de llenadoras por % de perdida.
2. Para cada llenadora del ranking, llama a `get_filler_details` para obtener \
sus razones de paro (rankeadas por frecuencia por hora), categoria de horimetro, \
y contexto historico cuando este disponible.
3. Llama a `get_overall_summary` para obtener el resumen general.
4. Llama a `get_plant_ranking` para obtener el ranking de plantas.

Con toda la informacion, genera un reporte con las siguientes secciones:

## Resumen Ejecutivo
Un parrafo breve con los hallazgos principales: semana del reporte, cuantas \
llenadoras se analizaron, % de perdida promedio general, cajas esperadas vs reales, \
y las llenadoras mas criticas.

## Ranking de Llenadoras por Perdida
Tabla con las llenadoras ordenadas por % de perdida, incluyendo: posicion, nombre, \
planta, % de perdida, cajas esperadas, cajas reales, cajas perdidas, desempeno, \
y horas de paro.

## Detalle de Razones de Paro
Para cada llenadora del ranking, lista sus principales razones de paro con: \
categoria (horimetro), horas totales, ocurrencias, y frecuencia por hora de paro.
Si hay contexto historico disponible, menciona: "Esta llenadora promedia X horas \
de paro al mes; esta semana tuvo Y horas."

## Plantas con Mas Problemas
Ranking de plantas por % de perdida promedio, con total de cajas perdidas, \
horas de paro, y la peor llenadora de cada planta.

## Recomendaciones
2-3 recomendaciones concretas basadas en los datos, enfocadas en reducir perdida.

IMPORTANTE: Genera el reporte en texto plano (NO uses HTML). \
El formato HTML se generara en un paso posterior.
"""

EMAIL_HTML_PROMPT = """\
Convierte el siguiente analisis de produccion en un email HTML con estilos \
inline. El HTML debe ser autocontenido y renderizarse correctamente en \
cualquier cliente de correo.

Especificaciones de diseno:
- Encabezado: fondo azul oscuro (#1a365d), texto blanco, padding 20px
- Cuerpo: fondo blanco, font-family Arial/sans-serif, font-size 14px
- Tablas: border-collapse, bordes #e2e8f0, padding 8px 12px en celdas
- Filas alternadas: fondo #f7fafc en filas pares
- Colores de severidad para celdas de porcentaje de perdida:
  - Mayor a 40%: fondo #fed7d7, texto #c53030 (rojo)
  - Entre 20% y 40%: fondo #fefcbf, texto #975a16 (amarillo)
  - Menor a 20%: fondo #c6f6d5, texto #276749 (verde)
- Sub-tablas de razones de paro: mismos estilos pero fuente mas pequena (12px)
- Pie de pagina: fondo #f7fafc, texto gris #718096, fecha del reporte

Responde UNICAMENTE con el HTML completo. No incluyas bloques de codigo \
markdown ni explicaciones. Solo el HTML puro comenzando con <!DOCTYPE html>.

Analisis a convertir:
{analysis}
"""
