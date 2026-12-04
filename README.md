# Agente para salud municipal | EP3 Observabilidad

Continuación del caso de atención primaria municipal de la EP1. El prototipo orienta a funcionarios en consultas administrativas, recupera protocolos locales, conserva contexto, registra decisiones y cambia su plan ante urgencias, datos sensibles o caídas del sistema.

## EP3 · Ejecutar y mostrar en vivo

### Desde el dashboard

```powershell
.\.venv\Scripts\python.exe -m src.salud_agent.ep3_web --abrir
```

En [el dashboard local](http://127.0.0.1:8765/) elija **Todos los casos** o un **Escenario** individual y pulse **Ejecutar agente**. El lote completo ejecuta las 24 consultas más una falla controlada. La página muestra métricas, trazas y tokens simulados de la nueva ejecución. Cada corrida se guarda en `runtime/ep3_web/`. Para detener el servidor iniciado en PowerShell, presione `Ctrl+C`. Si el puerto está ocupado, use `--puerto 8766`.

### Desde PowerShell

Con el entorno instalado, ejecute desde la raíz del repositorio:

```powershell
.\.venv\Scripts\python.exe -m src.salud_agent.ep3 --mostrar --abrir
```

En macOS o Linux use `.venv/bin/python` en lugar de `.\.venv\Scripts\python.exe`. La demo ejecuta ocho consultas sintéticas tres veces y provoca una falla de escritura controlada. Abre un dashboard interactivo y guarda `consultas.jsonl`, `trazas.jsonl` y `resumen.json` bajo `runtime/ep3/`. Las trazas se generan localmente sin API key. Tras instalar las dependencias, la demo funciona sin internet.

- **Para mostrar el flujo completo del agente:** filtre `urgencia` y compare su traza con `agenda`. En la terminal se ven el plan, la respuesta y la auditoría de cada caso.
- **Para mostrar una discrepancia:** elija `Discrepancia` y compare la ruta esperada y la observada de `caida_variante`.
- **Para mostrar el diagnóstico técnico:** elija `Falla controlada` y busque `persist (OSError)` en la traza.

Puede ejecutar un caso aislado con `--caso urgencia --repeticiones 1 --mostrar --abrir`. El dashboard también acepta una corrida guardada al abrir el `dashboard.html` que generó ese comando. Consulte [métricas y guion de defensa](docs/observabilidad_ep3.md), [captura del dashboard](evidence/ep3/dashboard.png) y [resultados de referencia](evidence/ep3/resumen.json).

### Simulación del uso de tokens de un LLM

```powershell
.\.venv\Scripts\python.exe -m src.salud_agent.ep3 --simular-tokens --sin-falla --abrir
```

La simulación ejecuta el agente local, arma el mismo texto de entrada del modo con LLM y usa una respuesta determinista como salida simulada. `tiktoken` cuenta los tokens de ambos textos con la codificación de referencia de `gpt-4o-mini`. Se pueden ver los totales y el desglose por consulta. La primera carga del vocabulario del tokenizador puede necesitar internet. Los conteos corresponden al contenido de la simulación y excluyen metadatos del proveedor, llamadas de API y consumo facturado. Evidencia en [`evidence/ep3_tokens`](evidence/ep3_tokens).

## Capacidades evaluadas

- Orquestación explícita con `LangGraph`.
- Consulta semántica de documentos con TF-IDF y similitud coseno.
- Herramientas de consulta, escritura de registros y escalamiento humano.
- Memoria de corto plazo por conversación y memoria de largo plazo en SQLite.
- Planificación adaptativa para rutas administrativa, sensible, contingencia y emergencia.
- Respuestas con fuentes, sanitización de datos personales y trazabilidad.
- Funcionamiento local sin API key; uso opcional de OpenAI si se configura una clave.

## Requisitos

- Python 3.12 (versión verificada: 3.12.14).
- Windows, macOS o Linux.
- No se requiere API key para ejecutar la demostración evaluada.

## Instalación en Windows

```powershell
git clone https://github.com/gonzalocastillo1483-art/caso_llm_rag_salud_municipal.git
cd caso_llm_rag_salud_municipal
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Si PowerShell bloquea la activación, se puede ejecutar directamente:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Ejecutar la demo

Con el entorno activado:

```powershell
python -m src.salud_agent.demo
```

Sin activar el entorno:

```powershell
.\.venv\Scripts\python.exe -m src.salud_agent.demo
```

La demo recorre cinco casos: cambio de hora, caída del sistema, privacidad de ficha clínica, urgencia y una consulta de seguimiento que usa memoria.

## Conversación interactiva

```powershell
python -m src.salud_agent.cli
```

Escriba `salir` para terminar.

## Pruebas

```powershell
python -m unittest discover -s tests -v
```

Resultado esperado: `Ran 12 tests` y `OK`. Las pruebas de EP3 cubren la traza de urgencia, el error de persistencia inyectado, la exclusión de texto personal y el conteo de tokens en rutas que omiten la generación. [Salida de pruebas](evidence/ep3_tokens/pruebas.txt).

## OpenAI opcional

El modo predeterminado usa un generador local determinista para que la evaluación sea reproducible. Para activar generación con un LLM:

```powershell
$env:OPENAI_API_KEY="su_clave"
$env:OPENAI_MODEL="gpt-4o-mini"
python -m src.salud_agent.demo
```

## Flujo del agente

```text
Consulta -> sanitizar/clasificar -> plan adaptativo
                |                       |
                | emergencia            | resto
                v                       v
          escalamiento humano     recuperar contexto
                                        |
                                  evaluar evidencia
                                   /            \
                             suficiente      insuficiente
                                 |                 |
                              responder       escalar
                                   \            /
                                    registrar
```

El detalle editable se encuentra en [`docs/arquitectura.mmd`](docs/arquitectura.mmd).

## Estructura

```text
src/salud_agent/       agente, memoria, planificación, herramientas y guardrails
data/source_documents/ protocolos simulados del caso
tests/                 pruebas automatizadas
docs/                  arquitectura, decisiones, casos y guía de exposición
prompts/                prompts optimizados
evidence/              resultados verificados
runtime/               memoria y registros creados al ejecutar (ignorado por Git)
```

## Alcance y seguridad

El agente no diagnostica, no prioriza clínicamente y no reemplaza a profesionales. Sanitiza RUT, correos y teléfonos antes de persistir; escala urgencias, ambigüedad y falta de evidencia; y registra fuentes y decisiones. Los documentos incluidos son simulados para fines académicos.

## Documentación de entrega

- [`docs/decisiones_diseno.md`](docs/decisiones_diseno.md): decisiones técnicas y limitaciones.
- [`docs/casos_prueba.md`](docs/casos_prueba.md): escenarios de demostración.
- [`docs/guion_presentacion.md`](docs/guion_presentacion.md): guion breve para la defensa.
- [`docs/uso_ia.md`](docs/uso_ia.md): declaración de uso responsable de IA.

