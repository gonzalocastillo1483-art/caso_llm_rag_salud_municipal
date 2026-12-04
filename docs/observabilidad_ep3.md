# Observabilidad del agente municipal

**Evaluación Parcial 3 · Gonzalo Castillo**

## Flujo medido

```mermaid
flowchart LR
    S[Casos sintéticos] --> A[Agente de la EP2]
    A --> G[Nodos de LangGraph]
    G --> T[Callback local]
    T --> J[Eventos JSONL por nodo]
    A --> Q[Resultado por consulta]
    Q --> M[Comparación con etiquetas y agregación]
    J --> M
    M --> D[Dashboard HTML interactivo]
```

`consultas.jsonl` contiene una fila por solicitud. `trazas.jsonl` contiene una fila por nodo ejecutado. `trace_id` une ambos archivos; `audit_id` vincula la consulta con el registro operativo cuando el agente lo devuelve. Cada evento registra inicio UTC, tiempo desde el inicio de la traza, duración, estado y tipo de error, cuando corresponde. Los resultados regulares y el fallo simulado se clasifican explícitamente.

## Indicadores y lectura

| Indicador | Cálculo | Corrida del 4 de diciembre de 2026 |
|---|---|---|
| Precisión operativa | Coincidencia conjunta de ruta y acción con la etiqueta esperada | 21/24 (87,5 %) |
| Acierto de fuente | Primera cita coincide con el documento esperado entre los casos etiquetados para fuente | 15/18 (83,3 %) |
| Consistencia | Casos con la misma combinación de ruta, acción y estado en todas sus repeticiones | 8/8 |
| Error técnico regular | Excepciones del agente en solicitudes del lote regular | 0/24 |
| Latencia | Mediana y P95 de la duración completa de `ask`, incluida la instrumentación. P95 por rango más cercano | 4,96 ms y 6,03 ms |
| CPU | Suma de diferencias de `process_time_ns` durante `ask` en las solicitudes regulares | 125 ms |

Datos completos en [`evidence/ep3`](../evidence/ep3). El lote es local, secuencial y de tamaño reducido. Los tiempos excluyen la indexación inicial, la importación de paquetes y la exportación del dashboard. CPU es tiempo del proceso, con resolución dependiente del sistema operativo. La coincidencia de ruta y acción no evalúa toda la redacción, y el acierto de fuente solo valida la primera cita.

### Simulación de tokens

En una corrida adicional con los mismos ocho casos y tres repeticiones por caso, 18 de las 24 consultas llegaron a generación. El prompt real del agente totalizó **10.292 tokens de entrada** y las respuestas locales simuladas totalizaron **3.963 de salida**. Los promedios por generación fueron 571,8 y 220,2 tokens, respectivamente. Las otras seis solicitudes escalaron antes de generar y registraron cero tokens. Se utilizó la codificación de `gpt-4o-mini` para contar contenido. No hubo llamadas de API ni medición de facturación. Los [resultados de la simulación](../evidence/ep3_tokens/resumen.json) se mantienen separados de la corrida de referencia.

## Evidencia que conviene abrir

| Comparación | Observación reproducible | Próximo experimento |
|---|---|---|
| `caida` y `caida_variante` | La caída explícita tomó la ruta de contingencia. «No funciona el sistema de agenda» tomó la ruta administrativa en tres ocasiones. | Añadir variantes etiquetadas y comprobar cobertura sin aumentar falsos positivos en agenda. |
| `urgencia` y `agenda` | Urgencia recorre `intake`, `plan`, `escalate` y `persist`; agenda incluye recuperación y respuesta. | Conservar como regresión el salto de recuperación ante la señal sintética de urgencia. |
| `falla_controlada` | La herramienta de registro lanzó `OSError`; `persist` quedó marcado como error y la solicitud quedó sin ID de auditoría. | Diseñar reintentos acotados con clave idempotente y verificar que se emita un solo registro por consulta. |
| Duraciones por nodo | `persist` registró la mayor mediana (2,23 ms); `retrieve` tuvo 0,78 ms. | Separar tiempos de escritura JSONL y SQLite y ejecutar carga concurrente con percentiles y errores por ruta. |

En la corrida de referencia se inyectó una falla mediante `patch.object` durante una invocación adicional. La demo actual usa las 24 consultas regulares. La telemetría no exporta consultas, respuestas, memoria ni mensajes de excepción. La demo fuerza la generación local y desactiva el trazado remoto de LangSmith. Para uso institucional se requiere revisar la memoria corta del agente, el tratamiento de texto que pueda contener datos personales, la retención de eventos y los permisos de acceso. El lote describe comportamiento técnico de un prototipo académico y usa protocolos simulados.

## Defensa individual en 20 minutos

1. **0–2 min.** Presentar el caso municipal y señalar dónde entran la recuperación, las decisiones y el registro.
2. **2–5 min.** Abrir el dashboard con `python -m src.salud_agent.ep3_web --abrir`. Seleccionar Todos los casos y pulsar Ejecutar agente.
3. **5–8 min.** Mostrar los indicadores principales. Comparar los tokens de una consulta de agenda y una de urgencia.
4. **8–10 min.** Filtrar discrepancias y comparar la ruta esperada y observada de `caida_variante` con el resultado de `caida`.
5. **10–20 min.** Defender la diferencia entre precisión y consistencia, el denominador de errores, las limitaciones de la muestra y cómo verificar las mejoras propuestas.

## Uso de IA

Codex se utilizó para apoyar la instrumentación, los casos sintéticos, las pruebas, el panel y la organización de la evidencia. Las cifras de referencia provienen de la ejecución registrada en los archivos JSON y JSONL.
