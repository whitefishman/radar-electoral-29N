# Radar electoral · 29N

Panel no oficial del Congreso de los Diputados para las generales del 29 de noviembre de 2026. Python + Streamlit. Sin base de datos. No es una predicción electoral.

## Publicación gratuita

1. Crear un repositorio **público** llamado `radar-electoral-29N` en https://github.com/new (puede inicializarse con README).
2. Extraer el ZIP y subir los archivos a la raíz del repositorio con Add file → Upload files. Incluir `app.py`, `electoral.py`, `fuentes.py`, `requirements.txt`, `test_electoral.py`, `bloques.py`, `test_bloques.py`, `ejemplo.json`, README y, opcionalmente, `.streamlit/config.toml` y `.gitignore`.
3. En https://share.streamlit.io/ pulsar Create app → Deploy a public app from GitHub, seleccionar el repositorio y la rama, y poner `app.py` como Main file path. Deploy.
4. Por defecto se intenta consultar 29N Responde. Para comprobar el panel antes de las elecciones seleccionar «Demostración ficticia». Los datos de prueba no se mezclan jamás con el directo.

### Fuente alternativa documentada (recomendada como respaldo)

Solicitar una clave gratuita para proyecto informativo en https://generales29n.com/datos/api/. En Streamlit, Settings → Secrets, añadir:

```toml
GENERALES29N_API_KEY = "TU_CLAVE"
```

No introducir la clave en GitHub. Seleccionar «Directo · Generales29N (API)» o «Histórico 2023 · Generales29N». Se consulta el manifiesto cada 30 segundos y las 52 provincias de una misma publicación; las publicaciones se cachean. La API documenta un máximo de 300 peticiones/minuto; si se supera, dejar de actualizar y esperar antes de volver a intentarlo. El historial de cambios es por sesión, no persistente.

## Ejecutar localmente

```bash
python -m pip install -r requirements.txt
python -m unittest -v
streamlit run app.py
```

## Cabecera de mayorías (v1.2)

- Barra apilada de 350 diputados: cada candidatura conserva su color para los escaños consolidados según criterio; gris oscuro para los escaños sensibles al margen, gris claro para los aún no clasificables y gris muy claro para los sin datos. Línea de mayoría absoluta en 176.
- Bloques analíticos: PP + Vox + UPN; PSOE + Frente Amplio (incluidas sus confluencias), Podemos, Sumar, ERC, EH Bildu, PNV, BNG y CC; Junts separado; Otros. Referencia: [investidura del 16/11/2023](https://www.congreso.es/es/notas-de-prensa?_notasprensa_mvcPath=detalle&_notasprensa_notaId=45970). Las candidaturas no reconocidas quedan fuera de ambos bloques; si obtienen escaños o aspiran a ellos se identifican individualmente. No se presupone ningún pacto.
- Por cada bloque: consolidados, reparto actual, distancia a 176, escaños en disputa entre bloques, posibilidades de ganar y riesgo de perder. Una disputa exclusivamente interna no modifica la mayoría de un bloque. Una misma plaza puede afectar a varios bloques, pero se cuenta una sola vez en el total general.
- Tabla de circunscripciones: titular provisional, ordinal de escaño, aspirantes, votos adicionales para cada aspirante, bloque y escrutinio. Filtro por bloque y exportación CSV.
- Por defecto, margen del 2% de votos válidos provinciales y escrutinio mínimo del 90%, ambos configurables. Si la provincia no alcanza ese escrutinio, el porcentaje no consta o el reparto no es verificable, se marca sin clasificar. Los escaños sin datos se mantienen dentro de los 350. Los escaños consolidados NO son definitivos.
- Se simula añadir el umbral a una candidatura cada vez, manteniendo el resto fijo; se identifican individualmente las plazas del defensor que perdería, sin duplicarlas cuando varias candidaturas aspiran a ellas. Los márgenes se buscan por bisección, con desempate provisional del motor. No es una simulación conjunta, una transferencia de votos, una estimación de votos pendientes ni una predicción. Al 100% de escrutinio un margen estrecho sigue siendo una medida de sensibilidad, no una confirmación de votos disponibles.
- Márgenes relativos ordenados de menor a mayor: muy ajustada (≤0,5%), alta (≤1%), moderada (≤2%), amplia (>2%). Se usa el total de votos válidos contabilizado, incluidos los blancos, y se redondea el umbral hacia abajo. No se estiman votos pendientes a partir del porcentaje de mesas; incluso el 100% comunicado no equivale a proclamación definitiva.
- 20 pruebas unitarias, incluyendo conservación de los 350 escaños, deduplicación, múltiples escaños por provincia, cambios internos de bloque, empates y cobertura parcial. No se ha ejecutado Streamlit en este entorno ni se ha verificado el directo.

## Metodología y limitaciones

- 52 circunscripciones, 350 escaños según el anexo del RD 806/2026. Madrid: 38; Cádiz: 8. Para 2023 se usa Madrid: 37; Cádiz: 9.
- D'Hondt con aritmética racional exacta, barrera del 3% de votos válidos (incluye votos en blanco), y elección por pluralidad en Ceuta y Melilla. Empates de cociente favorecen mayor número de votos; cuando también empata el total se señala la incertidumbre (no se simula el sorteo).
- Radar: votos que una candidatura necesitaría sumar para ganar el siguiente escaño dejando fijos los demás votos y blancos; se recalcula el reparto y el umbral. En empates exactos se aplica un criterio conservador. No equivale al margen de trasvase de votos ni a una estimación de la probabilidad de cambio. La tabla permite varias candidaturas aspirantes al mismo último escaño.
- No se calculan márgenes si la fuente no aporta todos los votos válidos, si el reparto informado discrepa del motor o existe un empate exacto en el corte. Si faltan provincias, se avisa y el total es parcial. El gráfico suma por siglas exactas, sin armonización política de coaliciones.
- El conector de 29N Responde está preparado para variantes habituales de JSON provincial, pero **el esquema real del directo no está verificado** antes del escrutinio. Si no encaja, no inventa resultados: se indica el problema y se puede elegir la API documentada. El archivo `ejemplo.json` contiene exclusivamente datos ficticios y documenta el formato de importación alternativo.
- El conector de Generales29N sigue su contrato publicado; no se ha probado contra el servicio autenticado por falta de clave. No se ha descargado ni validado el conjunto histórico real de 2023. El entorno de elaboración no tiene acceso directo a Internet ni Streamlit instalado: se ejecutaron pruebas unitarias del motor y conectores con fixtures y compilación sintáctica, no una prueba integral del despliegue.
- La web no guarda datos ni necesita servidor adicional. Las actualizaciones automáticas requieren una sesión abierta. Los márgenes a escrutinio bajo son volátiles.

## Fuentes

- 29N Responde: https://29nresponde.es/es/resultados/ y https://29nresponde.es/es/datos/ (reutilización con atribución).
- Generales29N / Color Vivo Internet: https://generales29n.com/datos/api/ (clave personal y condiciones de uso del proveedor).
- BOE, RD 806/2026: https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-20742
- LOREG: https://www.boe.es/buscar/act.php?id=BOE-A-1985-11672#a163
