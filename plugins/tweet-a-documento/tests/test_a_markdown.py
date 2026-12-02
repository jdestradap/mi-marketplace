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
