---
name: tweet-a-documento
description: Extrae un tweet o un hilo de X (twitter.com / x.com) a un documento markdown usando el Chrome del usuario (Claude in Chrome), con texto, autor, fecha, citas, imágenes y enlaces reales; opcionalmente lo sube como fuente a NotebookLM. Usar cuando el usuario pegue un enlace de x.com o twitter.com y pida guardarlo, extraerlo, pasarlo a documento o a NotebookLM, o diga "tweet a documento".
---

# Tweet a documento

Convierte un tweet o hilo en un archivo `.md` limpio. Usa el Chrome del usuario porque X no muestra hilos completos sin sesión iniciada y bloquea a los extractores.

Archivos de este skill (rutas relativas a la carpeta del skill):
- `scripts/extraer.js`: se ejecuta dentro de la pestaña; recorre el hilo y devuelve un JSON.
- `scripts/a_markdown.py`: pasa el JSON a markdown y baja las imágenes. Solo biblioteca estándar.

## Entradas

- **URL** del tweet (`x.com/<usuario>/status/<id>` o `twitter.com/...`). Si es de twitter.com, cambiar el dominio a x.com.
- **Carpeta destino**: la que diga el usuario. Si no dice, `~/Documents/tweets/`.

## Pasos

1. **Chrome.** Cargar las herramientas de Claude in Chrome en una sola llamada a ToolSearch (`tabs_context_mcp`, `tabs_create_mcp`, `navigate`, `javascript_tool`, `get_page_text`, `computer`). Llamar `tabs_context_mcp` y abrir una pestaña nueva; no reusar pestañas del usuario.
2. **Abrir el tweet** con `navigate` y esperar a que cargue. Si la página pide iniciar sesión, parar y pedirle al usuario que inicie sesión en X en su Chrome.
3. **Extraer.** Leer `scripts/extraer.js` y pasar su contenido completo a `javascript_tool`. Vuelve de inmediato con `"iniciado"`: el script corre en segundo plano (recorre el hilo con scroll) para no chocar con el límite de 45 s de la herramienta.
   - Consultar cada ~5 s con `javascript_tool`: `await new Promise(r => setTimeout(r, 5000)); window.__tweetADocumentoEstado + " " + window.__tweetADocumentoResumen`, hasta que diga `listo` o `error`.
   - `listo` trae un resumen (tweets, truncados, videos, citas) y descarga `tweet-<id>.json` a `~/Downloads/`.
   - Si el resumen trae `"error"`, contárselo al usuario y parar.
   - Si `truncados` > 0: avisar; el conversor lo anota en el documento con el enlace al tweet.
   - **La descarga es el único canal del JSON al disco.** No intentar sacar el JSON leyéndolo con `javascript_tool` ni codificarlo para pasar los filtros de la herramienta. Si el archivo no aparece en `~/Downloads/` a los pocos segundos, Chrome bloqueó la descarga automática (pasa desde la segunda en x.com): pedirle al usuario que la permita desde el ícono de descarga bloqueada en la barra de direcciones, o en Configuración → Privacidad → Configuración de sitios → Descargas automáticas → permitir x.com. Es una configuración de su navegador: no cambiarla por él. Luego volver a correr el script.
4. **Convertir.**
   ```bash
   python3 <carpeta-del-skill>/scripts/a_markdown.py ~/Downloads/tweet-<id>.json <carpeta-destino>
   ```
   Imprime la ruta del `.md`. Opciones: `--sin-imagenes` (deja los enlaces a pbs.twimg.com), `--sin-resolver` (no sigue t.co).
5. **Revisar** el `.md`: que el texto no esté vacío y que el número de tweets cuadre con lo que se ve en la página. Borrar el JSON de `~/Downloads/` después de convertir.
6. **Contarle al usuario**: la ruta del archivo, cuántos tweets, y los avisos (tweets cortados, videos). Si hay video, ofrecer transcribirlo con el skill `ingest-video`. Si el hilo enlaza un PDF o artículo, ofrecer bajarlo también.

## Subir a NotebookLM (opcional)

Solo si el usuario lo pide, y **confirmando antes cada vez**: sube contenido a su cuenta de Google.

1. Preguntar a qué cuaderno va (uno existente por nombre o uno nuevo).
2. En una pestaña nueva, `navigate` a `https://notebooklm.google.com/`. Si pide iniciar sesión, parar y pedírselo al usuario.
3. Abrir o crear el cuaderno. "Agregar fuente" / "Add source" → "Texto copiado" / "Copied text".
4. Pegar el contenido del `.md` sin el encabezado YAML. Mantener la línea de título y la URL del tweet para que NotebookLM la cite. Insertar.
5. Confirmar con una captura (`computer` screenshot) que la fuente aparece en la lista, y darle al usuario el enlace al cuaderno.

Las imágenes no se suben con "Texto copiado". Si el usuario las quiere, subir el `.md` y las imágenes como archivos con `file_upload`.

No subir a NotebookLM nada que venga de repositorios o wikis privadas del usuario sin su orden explícita; este skill solo sube el tweet extraído.

## Límites

- Depende de la estructura de la página de X (revisada el 2026-12-02: un `<article>` por tweet, la cita como `<article>` anidado, el texto en `div[lang]`, la fecha sacada del id). Si X cambia su página, el script puede devolver "No se encontró el tweet principal". En ese caso, plan B: `get_page_text` sobre la pestaña y armar el markdown a mano, avisando que fue manual.
- Solo junta los tweets seguidos del mismo autor (el hilo). Las respuestas de otros se ignoran.
- Los artículos largos de X (X Articles) se detectan por `[data-article-part='body']`: el cuerpo se pasa a markdown (títulos, listas, enlaces, negritas) con la portada arriba y cada figura en su lugar; el documento toma el título del artículo y `tipo: articulo-x`.
- Si Chrome bloqueó una descarga y luego el usuario la permitió, puede guardar la vieja como `tweet-<id>.json` y la nueva como `tweet-<id> (1).json`: usar la más reciente.
