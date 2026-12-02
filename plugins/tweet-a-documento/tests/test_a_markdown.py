import json
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "skills" / "tweet-a-documento" / "scripts"))

import a_markdown  # noqa: E402


def cargar():
    return json.loads((AQUI / "fixtures" / "hilo.json").read_text(encoding="utf-8"))


class PruebasAMarkdown(unittest.TestCase):
    def convertir(self, datos=None, resolver=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        salida = a_markdown.a_markdown(datos or cargar(), Path(tmp.name), imagenes=False, resolver=resolver)
        return salida, salida.read_text(encoding="utf-8")

    def test_nombre_y_encabezado(self):
        salida, md = self.convertir()
        self.assertEqual(salida.name, "autora-100.md")
        self.assertTrue(md.startswith("---\ntipo: tweet\n"))
        self.assertIn('usuario: "@Autora"', md)
        self.assertIn("tweets: 3", md)
        self.assertIn("# Hilo de @Autora (2026-11-30)", md)

    def test_numera_el_hilo(self):
        _, md = self.convertir()
        for n in ("## 1/3", "## 2/3", "## 3/3"):
            self.assertIn(n, md)

    def test_enlaces_sin_resolver_usan_texto_visible(self):
        _, md = self.convertir()
        self.assertIn("https://example.com/paper.pdf", md)
        self.assertNotIn("](https://t.co/abc)", md)
        self.assertIn("## Enlaces del hilo", md)

    def test_enlaces_resueltos(self):
        _, md = self.convertir(resolver=lambda u: "https://real.example/doc" if u.endswith("abc") else None)
        self.assertIn("https://real.example/doc", md)

    def test_cita_imagen_video_y_avisos(self):
        _, md = self.convertir()
        self.assertIn("> Cita de @otro:", md)
        self.assertIn("![imagen 1](https://pbs.twimg.com/media/X.jpg?name=orig)", md)
        self.assertIn("_Video: [ver en X](https://x.com/Autora/status/102)_", md)
        self.assertIn("quedó cortado", md)
        self.assertIn("ingest-video", md)

    def test_tweet_suelto_no_numera(self):
        datos = cargar()
        datos["tweets"] = datos["tweets"][:1]
        _, md = self.convertir(datos)
        self.assertNotIn("## 1/1", md)
        self.assertIn("# Tweet de @Autora", md)

    def test_articulo_pone_titulo_portada_e_imagenes_en_su_lugar(self):
        datos = {
            "tweets": [
                {
                    "id": "200",
                    "usuario": "@autora",
                    "nombre": "Autora",
                    "fecha": "2026-11-20T10:00:00.000Z",
                    "url": "https://x.com/autora/status/200",
                    "texto": "Intro.\n\n### Sección\n\n[[imagen:1]]\n\n- punto\n\n[[imagen:9]]",
                    "articulo": {"titulo": "Mi artículo", "portada": "https://pbs.twimg.com/media/P.jpg?name=orig"},
                    "truncado": False,
                    "cita": None,
                    "imagenes": ["https://pbs.twimg.com/media/A.jpg?name=orig", "https://pbs.twimg.com/media/B.jpg?name=orig"],
                    "video": False,
                    "tarjeta": None,
                }
            ]
        }
        _, md = self.convertir(datos)
        self.assertIn("tipo: articulo-x", md)
        self.assertIn("# Mi artículo (2026-11-20)", md)
        self.assertLess(md.index("media/P.jpg"), md.index("Intro."))  # portada antes del cuerpo
        self.assertLess(md.index("### Sección"), md.index("media/A.jpg"))  # figura en su lugar
        self.assertLess(md.index("media/A.jpg"), md.index("- punto"))
        self.assertIn("media/B.jpg", md)  # la no referenciada va al final
        self.assertNotIn("[[imagen:", md)  # marcas inválidas se quitan

    def test_negrita_doble_y_titulos_con_negrita(self):
        datos = cargar()
        datos["tweets"] = datos["tweets"][:1]
        datos["tweets"][0]["texto"] = "### ****Sección****\n\n****Idea clave****. Resto **normal**."
        _, md = self.convertir(datos)
        self.assertIn("### Sección\n", md)
        self.assertIn("**Idea clave**. Resto **normal**.", md)
        self.assertNotIn("****", md)

    def test_sin_tweets_falla(self):
        with self.assertRaises(ValueError):
            self.convertir({"tweets": []})

    def test_main_reporta_error_de_extraccion(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "e.json"
            f.write_text(json.dumps({"error": "no es un tweet"}), encoding="utf-8")
            self.assertEqual(a_markdown.main([str(f), d, "--sin-resolver"]), 1)


if __name__ == "__main__":
    unittest.main()
