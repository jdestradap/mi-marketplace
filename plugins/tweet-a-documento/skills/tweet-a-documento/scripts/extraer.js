// Extrae un tweet o hilo de la página abierta en x.com. El JSON completo queda en
// window.__tweetADocumento y se descarga como tweet-<id>.json; el resumen, en
// window.__tweetADocumentoResumen.
// Se ejecuta dentro de la pestaña con la herramienta javascript_tool de Claude in Chrome.
//
// Notas sobre el DOM de X (revisado el 2026-12-02):
// - Casi no quedan atributos data-testid. Cada tweet es un <article>; el tweet citado
//   va como <article> anidado dentro del que lo cita.
// - No hay <time>: la fecha sale del id (snowflake) del tweet.
// - El texto va en divs con atributo lang. Los enlaces son t.co con texto visible recortado.
// - La lista es virtual: lo que sale de pantalla se borra, así que se recorre con scroll.
(() => {
  // Corre en segundo plano: la llamada vuelve de inmediato con "iniciado" y Claude
  // consulta window.__tweetADocumentoEstado hasta que diga "listo" o "error".
  if (window.__tweetADocumentoEstado === "corriendo") return "ya está corriendo";
  const correr = async () => {
  const esperar = (ms) => new Promise((r) => setTimeout(r, ms));
  const m = location.pathname.match(/^\/([^/]+)\/status\/(\d+)/);
  if (!m) return JSON.stringify({ error: "La pestaña no está en un tweet (x.com/<usuario>/status/<id>)." });
  const idFocal = m[2];

  const EPOCA_X = 1288834974657n;
  const fechaDeId = (id) => {
    try { return new Date(Number((BigInt(id) >> 22n) + EPOCA_X)).toISOString(); } catch { return null; }
  };
  const STATUS = /^\/([A-Za-z0-9_]+)\/status\/(\d+)$/;

  // Elementos de `raiz` que no están dentro de un <article> anidado (el tweet citado).
  const propios = (raiz, selector) =>
    [...raiz.querySelectorAll(selector)].filter((e) => e.closest("article") === raiz);

  const textoDe = (divs) =>
    divs
      .map((div) => {
        let t = div.innerText;
        div.querySelectorAll("a[href^='https://t.co/']").forEach((a) => {
          const visible = a.innerText.trim();
          if (visible && t.includes(visible)) t = t.replace(visible, `[${visible.replace(/…$/, "")}](${a.href})`);
        });
        return t.trim();
      })
      .filter(Boolean)
      .join("\n\n");

  const imagenOrig = (s) =>
    /name=/.test(s) ? s.replace(/name=[^&]+/, "name=orig") : s + (s.includes("?") ? "&" : "?") + "name=orig";

  // Artículos largos de X: el cuerpo es HTML con estructura (p, h3, ul, figure...).
  // Se pasa a markdown aquí; cada figura queda como [[imagen:N]] (N cuenta desde 1
  // en la lista de imágenes) para que el conversor la ponga en su lugar.
  const enLinea = (n) => {
    if (n.nodeType === Node.TEXT_NODE) return n.textContent;
    if (n.nodeType !== Node.ELEMENT_NODE) return "";
    const dentro = [...n.childNodes].map(enLinea).join("");
    switch (n.tagName) {
      case "A": {
        const href = n.href || "";
        return href && dentro.trim() ? `[${dentro.trim()}](${href})` : dentro;
      }
      case "STRONG": case "B": {
        // X anida dos etiquetas de negrita; se evita "****texto****".
        const d = dentro.trim().replace(/^\*\*([\s\S]*)\*\*$/, "$1");
        return d ? `**${d}**` : dentro;
      }
      case "EM": case "I": return dentro.trim() ? `*${dentro.trim()}*` : dentro;
      case "CODE": return "`" + n.textContent + "`";
      case "BR": return "\n";
      case "IMG": return "";
      default: return dentro;
    }
  };
  const aBloques = (cont, imagenes) =>
    [...cont.children]
      .map((el) => {
        const tag = el.tagName;
        if (tag === "STYLE" || tag === "SCRIPT" || tag === "NOSCRIPT") return ""; // el cuerpo trae su CSS
        if (/^H[1-6]$/.test(tag)) return "#".repeat(Math.max(2, Number(tag[1]))) + " " + el.innerText.replace(/\s+/g, " ").trim();
        if (tag === "P") return enLinea(el).trim();
        if (tag === "UL" || tag === "OL")
          return [...el.children]
            .filter((li) => li.tagName === "LI")
            .map((li, k) => (tag === "OL" ? `${k + 1}. ` : "- ") + enLinea(li).trim())
            .join("\n");
        if (tag === "BLOCKQUOTE") return enLinea(el).trim().split("\n").map((l) => "> " + l).join("\n");
        if (tag === "PRE") return "```\n" + el.innerText.replace(/\n$/, "") + "\n```";
        if (tag === "FIGURE") {
          const marcas = [...el.querySelectorAll("img")]
            .filter((i) => i.src.includes("pbs.twimg.com/"))
            .map((i) => { imagenes.push(imagenOrig(i.src)); return `[[imagen:${imagenes.length}]]`; });
          const pie = el.querySelector("figcaption");
          return marcas.join("\n\n") + (pie && pie.innerText.trim() ? `\n\n*${pie.innerText.trim()}*` : "");
        }
        if (tag === "HR") return "---";
        if (el.children.length) return aBloques(el, imagenes);
        return enLinea(el).trim();
      })
      .filter(Boolean)
      .join("\n\n");

  const idDeEnlaces = (raiz) =>
    [...raiz.querySelectorAll("a[href*='/status/']")]
      .map((a) => (a.getAttribute("href").match(STATUS) || [])[2])
      .find(Boolean);

  const leer = (art) => {
    const anidado = art.querySelector("article");
    const idCitado = anidado ? idDeEnlaces(anidado) : null;
    // La tarjeta del citado trae un enlace sin texto fuera del <article> anidado:
    // se descarta, y se prefiere el enlace con texto (la fecha).
    const candidatos = propios(art, "a[href*='/status/']").filter((a) => {
      const mm = a.getAttribute("href").match(STATUS);
      return mm && mm[2] !== idCitado;
    });
    const enlace = candidatos.find((a) => a.innerText.trim()) || candidatos[0];
    if (!enlace) return null; // anuncios y bloques sin tweet
    const [, usuario, id] = enlace.getAttribute("href").match(STATUS);
    const nombre =
      propios(art, `a[href='/${usuario}']`).map((a) => a.innerText.trim()).find((t) => t && !t.startsWith("@")) || "";
    const divsTexto = propios(art, "div[lang]");
    let texto = textoDe(divsTexto);
    const cuerpo = art.querySelector("[data-article-part='body']");
    let articulo = null;
    if (cuerpo) {
      const imgsArticulo = [];
      texto = aBloques(cuerpo, imgsArticulo);
      const portada = art.querySelector("[data-article-part='cover'] img");
      articulo = {
        titulo: (art.querySelector("[data-article-part='title']")?.innerText || "").trim(),
        portada: portada ? imagenOrig(portada.src) : null,
        imagenes: imgsArticulo,
      };
    }

    let cita = null;
    if (anidado) {
      const ec = [...anidado.querySelectorAll("a[href*='/status/']")].find((a) => STATUS.test(a.getAttribute("href")));
      cita = {
        usuario: ec ? "@" + ec.getAttribute("href").match(STATUS)[1] : "",
        url: ec ? "https://x.com" + ec.getAttribute("href") : null,
        texto: textoDe([...anidado.querySelectorAll("div[lang]")]),
      };
    }

    const imagenes = articulo
      ? articulo.imagenes
      : propios(art, "img")
          .map((i) => i.src)
          .filter((s) => s.includes("pbs.twimg.com/media/"))
          .map(imagenOrig)
          .filter((v, i, a) => a.indexOf(v) === i);
    const video =
      propios(art, "video").length > 0 ||
      propios(art, "img").some((i) => /video_thumb|amplify_video|tweet_video/.test(i.src));
    const truncado = propios(art, "a, button, span").some((e) =>
      /^(Show more|Mostrar más)$/i.test((e.innerText || "").trim())
    );
    const enTexto = new Set(divsTexto.flatMap((d) => [...d.querySelectorAll("a")]));
    const tarjeta = propios(art, "a[href^='https://t.co/']").find((a) => !enTexto.has(a));

    return {
      id,
      usuario: "@" + usuario,
      nombre,
      fecha: fechaDeId(id),
      url: `https://x.com/${usuario}/status/${id}`,
      texto,
      articulo: articulo ? { titulo: articulo.titulo, portada: articulo.portada } : null,
      truncado,
      cita,
      imagenes,
      video,
      tarjeta: tarjeta ? { url: tarjeta.href, texto: tarjeta.innerText.replace(/\s+/g, " ").trim() } : null,
    };
  };

  const vistos = new Map();
  const recoger = () => {
    document.querySelectorAll("article").forEach((art) => {
      if (art.parentElement && art.parentElement.closest("article")) return; // citado: se lee con su padre
      const t = leer(art);
      if (!t) return;
      const y = art.getBoundingClientRect().top + window.scrollY;
      const previo = vistos.get(t.id);
      if (!previo || t.texto.length > previo.t.texto.length) vistos.set(t.id, { t, y });
    });
  };
  const ordenados = () => [...vistos.values()].sort((a, b) => a.y - b.y).map((v) => v.t);
  const hiloTerminado = () => {
    const lista = ordenados();
    const i = lista.findIndex((t) => t.id === idFocal);
    if (i < 0) return false;
    const autor = lista[i].usuario.toLowerCase();
    return lista.slice(i + 1).some((t) => t.usuario.toLowerCase() !== autor);
  };

  window.scrollTo(0, 0);
  await esperar(1000);
  let quietos = 0;
  for (let paso = 0; paso < 40 && quietos < 3; paso++) {
    const antes = vistos.size;
    recoger();
    if (hiloTerminado()) break;
    const alFinal = window.innerHeight + window.scrollY >= document.body.scrollHeight - 5;
    quietos = vistos.size === antes && alFinal ? quietos + 1 : 0;
    window.scrollBy(0, Math.round(window.innerHeight * 0.8));
    await esperar(900);
  }
  recoger();

  const lista = ordenados();
  const i = lista.findIndex((t) => t.id === idFocal);
  if (i < 0) return JSON.stringify({ error: "No se encontró el tweet principal. ¿Cargó del todo? ¿Pide iniciar sesión? ¿Cambió el DOM de X?" });
  const autor = lista[i].usuario.toLowerCase();
  let ini = i;
  while (ini > 0 && lista[ini - 1].usuario.toLowerCase() === autor) ini--;
  let fin = i;
  while (fin + 1 < lista.length && lista[fin + 1].usuario.toLowerCase() === autor) fin++;
  const hilo = lista.slice(ini, fin + 1);

  const resultado = { fuente: location.href, extraido: new Date().toISOString(), id_focal: idFocal, tweets: hilo };
  window.__tweetADocumento = resultado;
  const json = JSON.stringify(resultado, null, 2);

  // La descarga es el único canal hacia el disco. Chrome bloquea las descargas
  // automáticas repetidas de un mismo sitio hasta que el usuario las permite.
  {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([json], { type: "application/json" }));
    a.download = `tweet-${idFocal}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  return JSON.stringify({
    archivo: `tweet-${idFocal}.json`,
    tweets: hilo.length,
    autor: hilo[0].usuario,
    caracteres: hilo.reduce((s, t) => s + t.texto.length, 0),
    truncados: hilo.filter((t) => t.truncado).length,
    con_video: hilo.filter((t) => t.video).length,
    con_cita: hilo.filter((t) => t.cita).length,
    imagenes: hilo.reduce((s, t) => s + t.imagenes.length, 0),
    articulo: hilo.some((t) => t.articulo),
  });
  };
  window.__tweetADocumento = null;
  window.__tweetADocumentoResumen = null;
  window.__tweetADocumentoEstado = "corriendo";
  correr()
    .then((r) => { window.__tweetADocumentoResumen = r; window.__tweetADocumentoEstado = "listo"; })
    .catch((e) => { window.__tweetADocumentoResumen = String(e); window.__tweetADocumentoEstado = "error"; });
  return "iniciado";
})();
