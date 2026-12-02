# tweet-a-documento

Pasa un tweet o un hilo de X a un documento markdown, usando tu propio Chrome con la extensión Claude in Chrome (X no muestra hilos sin sesión iniciada).

```
/plugin install tweet-a-documento --marketplace jdestradap/mi-marketplace
```

Uso:

```
/tweet-a-documento https://x.com/usuario/status/123
```

o en lenguaje natural: "guárdame este hilo como documento y súbelo a NotebookLM".

## Qué produce

`~/Documents/tweets/<usuario>-<id>.md` (o la carpeta que digas), con:

- encabezado YAML: autor, usuario, URL, fecha, número de tweets;
- cada tweet del hilo numerado, con citas, imágenes (bajadas a `<usuario>-<id>/`) y enlaces reales en vez de t.co;
- lista de enlaces del hilo y avisos (tweets cortados, videos).

Opcional: lo sube a un cuaderno de NotebookLM como "Texto copiado", preguntándote antes.

## Requisitos

- Extensión Claude in Chrome conectada, con sesión iniciada en x.com.
- Python 3.9+ (sin dependencias).
- Permitir descargas automáticas de x.com en Chrome (el script baja el JSON del hilo; Chrome bloquea la segunda descarga automática de un sitio hasta que la permites).

## Pruebas

```bash
python3 -m unittest discover -s tests -v
```
