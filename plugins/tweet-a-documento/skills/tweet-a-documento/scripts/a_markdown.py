#!/usr/bin/env python3
"""Convierte el JSON que produce extraer.js en un documento markdown.

Uso:
    python3 a_markdown.py <tweet-ID.json> <carpeta-destino> [--sin-imagenes] [--sin-resolver]

Crea <carpeta>/<usuario>-<id>.md y, si hay imágenes, <carpeta>/<usuario>-<id>/img-N.jpg.
Solo usa la biblioteca estándar.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

AGENTE = "Mozilla/5.0 (compatible; tweet-a-documento)"
TCO = re.compile(r"\[([^\]]*)\]\((https?://t\.co/[A-Za-z0-9]+)\)")
MARCA_IMG = re.compile(r"\[\[imagen:(\d+)\]\]")
NEGRITA_DOBLE = re.compile(r"\*{4}(.+?)\*{4}")
TITULO_NEGRITA = re.compile(r"^(#{1,6} )\*+(.+?)\*+[ \t]*$", re.M)


def resolver_tco(url: str, timeout: float = 8.0) -> str | None:
    """Sigue la redirección de t.co. Devuelve None si no se puede."""
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            final = r.geturl()
            return None if "t.co/" in final else final
    except Exception:
        return None


def reemplazar_enlaces(texto: str, resolver) -> tuple[str, list[str]]:
    """Cambia [visible](t.co) por la URL real. Devuelve el texto y la lista de URLs."""
    urls: list[str] = []

    def cambio(m: re.Match) -> str:
        visible, tco = m.group(1), m.group(2)
        real = resolver(tco) if resolver else None
        if not real:
            real = visible if visible.startswith("http") else tco
        urls.append(real)
        return real

    return TCO.sub(cambio, texto), urls


def nombre_base(tweets: list[dict]) -> str:
    primero = tweets[0]
    return f"{primero['usuario'].lstrip('@').lower()}-{primero['id']}"


def descargar(url: str, destino: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=20) as r:
            destino.write_bytes(r.read())
        return True
    except Exception:
        return False


def cita_md(texto: str) -> str:
    return "\n".join("> " + linea if linea else ">" for linea in texto.splitlines())


def a_markdown(datos: dict, carpeta: Path, imagenes: bool = True, resolver=resolver_tco) -> Path:
    tweets = datos.get("tweets") or []
    if not tweets:
        raise ValueError("El JSON no trae tweets.")
    base = nombre_base(tweets)
    carpeta.mkdir(parents=True, exist_ok=True)
    dir_img = carpeta / base
    primero = tweets[0]
    total = len(tweets)
    todas_urls: list[str] = []
    avisos: list[str] = []

    cuerpo: list[str] = []
    n_img = 0

    def imagen_md(url: str) -> str:
        nonlocal n_img
        n_img += 1
        if imagenes:
            dir_img.mkdir(exist_ok=True)
            archivo = dir_img / f"img-{n_img}.jpg"
            if descargar(url, archivo):
                return f"![imagen {n_img}]({base}/{archivo.name})"
        return f"![imagen {n_img}]({url})"

    articulo = next((t["articulo"] for t in tweets if t.get("articulo")), None)
    if articulo and articulo.get("portada"):
        cuerpo += [imagen_md(articulo["portada"]), ""]

    for i, t in enumerate(tweets, 1):
        if total > 1:
            cuerpo.append(f"## {i}/{total}")
            cuerpo.append("")
        texto, urls = reemplazar_enlaces(t.get("texto", ""), resolver)
        todas_urls += urls
        # Las figuras de un artículo vienen como [[imagen:N]] y se ponen en su lugar.
        lista_img = t.get("imagenes") or []
        usadas: set[int] = set()

        def poner(m: re.Match) -> str:
            k = int(m.group(1))
            if 1 <= k <= len(lista_img):
                usadas.add(k)
                return imagen_md(lista_img[k - 1])
            return ""

        texto = MARCA_IMG.sub(poner, texto)
        # Títulos con negrita adentro ("### ****x****") quedan como "### x".
        texto = TITULO_NEGRITA.sub(lambda m: m.group(1) + m.group(2).strip(), texto)
        texto = NEGRITA_DOBLE.sub(r"**\1**", texto)
        cuerpo.append(texto.strip() or "_(sin texto)_")
        cuerpo.append("")
        if t.get("truncado"):
            avisos.append(f"El tweet {i} quedó cortado (\"Mostrar más\"): {t['url']}")
        if t.get("cita"):
            c = t["cita"]
            texto_cita, urls_cita = reemplazar_enlaces(c.get("texto", ""), resolver)
            todas_urls += urls_cita
            cuerpo.append(cita_md(f"Cita de {c.get('usuario') or 'otro usuario'}:\n{texto_cita.strip()}"))
            cuerpo.append("")
        for k, url in enumerate(lista_img, 1):
            if k in usadas:
                continue
            cuerpo.append(imagen_md(url))
            cuerpo.append("")
        if t.get("video"):
            cuerpo.append(f"_Video: [ver en X]({t['url']})_")
            cuerpo.append("")
            avisos.append(f"El tweet {i} trae video; se puede transcribir con ingest-video.")
        if t.get("tarjeta"):
            tj = t["tarjeta"]
            url_tj = tj["url"]
            if "t.co/" in url_tj and resolver:
                url_tj = resolver(url_tj) or url_tj
            todas_urls.append(url_tj)
            cuerpo.append(f"Enlace: [{tj.get('texto') or url_tj}]({url_tj})")
            cuerpo.append("")

    fecha = (primero.get("fecha") or "")[:10]
    usuario = primero["usuario"]
    if articulo and articulo.get("titulo"):
        titulo = articulo["titulo"]
    else:
        titulo = f"Hilo de {usuario}" if total > 1 else f"Tweet de {usuario}"
    unicas = list(dict.fromkeys(u for u in todas_urls if u))

    encabezado = [
        "---",
        f"tipo: {'articulo-x' if articulo else 'tweet'}",
        f"autor: {json.dumps(primero.get('nombre') or '', ensure_ascii=False)}",
        f"usuario: \"{usuario}\"",
        f"url: {primero['url']}",
        f"fecha: {primero.get('fecha') or ''}",
        f"tweets: {total}",
        f"extraido: {datetime.now().strftime('%Y-%m-%d')}",
        "---",
        "",
        f"# {titulo}" + (f" ({fecha})" if fecha else ""),
        "",
        f"{primero.get('nombre') or usuario} · [{primero['url']}]({primero['url']})",
        "",
    ]
    pie: list[str] = []
    if unicas:
        pie += ["## Enlaces del hilo", ""] + [f"- {u}" for u in unicas] + [""]
    if avisos:
        pie += ["## Avisos de la extracción", ""] + [f"- {a}" for a in avisos] + [""]

    salida = carpeta / f"{base}.md"
    salida.write_text("\n".join(encabezado + cuerpo + pie).rstrip() + "\n", encoding="utf-8")
    return salida


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("json")
    p.add_argument("carpeta")
    p.add_argument("--sin-imagenes", action="store_true", help="no descarga las imágenes; deja el enlace")
    p.add_argument("--sin-resolver", action="store_true", help="no sigue las redirecciones de t.co")
    a = p.parse_args(argv)
    datos = json.loads(Path(a.json).expanduser().read_text(encoding="utf-8"))
    if "error" in datos:
        print(f"Error de la extracción: {datos['error']}", file=sys.stderr)
        return 1
    salida = a_markdown(
        datos,
        Path(a.carpeta).expanduser(),
        imagenes=not a.sin_imagenes,
        resolver=None if a.sin_resolver else resolver_tco,
    )
    print(salida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
