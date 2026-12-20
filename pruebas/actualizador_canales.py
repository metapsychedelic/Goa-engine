"""Pruebas del actualizador con Git local, sin red, systemd ni MIDI.
Ejecutar: python -m unittest pruebas.actualizador_canales
"""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goa import actualizar as a


def git(path, *args):
    r = subprocess.run(["git", "-C", str(path), *args], check=True,
                       capture_output=True, text=True)
    return r.stdout.strip()


class Canales(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.origin, self.dev, self.pi = (root / n for n in ("origin", "dev", "pi"))
        self.origin.mkdir()
        git(self.origin, "init", "--bare", "-b", "main")
        self.dev.mkdir()
        git(self.dev, "init", "-b", "main")
        git(self.dev, "config", "user.name", "Tests")
        git(self.dev, "config", "user.email", "test@example.invalid")
        git(self.dev, "remote", "add", "origin", str(self.origin))
        (self.dev / "goa").mkdir()
        self.base = self.commit("0.207.0")
        git(self.dev, "branch", a.RESPALDO)
        git(self.dev, "push", "origin", "main", a.RESPALDO)
        subprocess.run(["git", "clone", "--single-branch", str(self.origin), str(self.pi)],
                       check=True, capture_output=True)
        self.stable = self.commit("0.208.0")
        git(self.dev, "push", "origin", "main")
        git(self.dev, "checkout", "-b", a.BETA)
        self.beta = self.commit("0.209.0")
        git(self.dev, "push", "origin", a.BETA)
        self.config = root / "config.toml"
        self.config.write_text("prueba = true\n")
        # Probe inspects actual candidate checked out in an isolated worktree.
        self.probe = patch.object(a, "_probar", side_effect=self.probar)
        self.probe.start()
        self.addCleanup(self.probe.stop)

    def commit(self, version):
        (self.dev / "goa/__init__.py").write_text(f'__version__ = "{version}"\n')
        git(self.dev, "add", ".")
        git(self.dev, "commit", "-m", version)
        return git(self.dev, "rev-parse", "HEAD")

    def probar(self, carpeta, config):
        self.assertNotEqual(Path(carpeta), self.pi)
        self.assertEqual(Path(config), self.config)
        self.assertTrue((Path(carpeta) / "goa/__init__.py").is_file())
        self.assertEqual(self.config.read_text(), "prueba = true\n")
        return None

    def head(self):
        return git(self.pi, "rev-parse", "HEAD")

    def test_canales_y_retorno(self):
        self.assertEqual(a.estado(self.pi)["version_nueva"], "0.208.0")
        a.actualizar(self.config, self.pi)
        self.assertEqual(self.head(), self.stable)
        a.actualizar(self.config, self.pi, a.BETA)
        self.assertEqual(self.head(), self.beta)
        self.assertEqual(a.estado(self.pi)["canal"], "beta")
        self.assertFalse(a.estado(self.pi)["en_anterior"])
        self.assertEqual(a.versiones(self.pi)[0]["version"], "0.209.0")
        # Default app update remains on beta.
        self.assertFalse(a.actualizar(self.config, self.pi)["cambio"])
        a.anterior(self.config, self.pi)
        self.assertEqual(self.head(), self.stable)
        a.actualizar(self.config, self.pi, a.RAMA)
        self.assertEqual(a.estado(self.pi)["canal"], "estable")

    def test_consulta_canal_explicito_sin_instalar(self):
        estado = a.estado(self.pi, canal="beta")
        self.assertEqual(estado["canal_instalado"], "estable")
        self.assertEqual(estado["canal_destino"], "beta")
        self.assertEqual(estado["version_nueva"], "0.209.0")
        self.assertTrue(estado["cambio_canal"])
        self.assertEqual(self.head(), self.base)

    def test_cambio_canal_mismo_commit(self):
        a.actualizar(self.config, self.pi)
        # Beta apunta al mismo código; eso no impide seleccionar su rama.
        git(self.dev, "push", "origin", f"+{self.stable}:refs/heads/{a.BETA}")
        d = a.estado(self.pi, canal="beta")
        self.assertTrue(d["hay_nueva"])
        self.assertFalse(d["reinstala"])
        self.assertFalse(a.actualizar(self.config, self.pi, a.BETA)["cambio"])
        self.assertEqual(a.estado(self.pi, buscar=False)["canal_instalado"], "beta")

    def test_canal_no_permitido(self):
        for nombre in ("--help", "../main", "origin/main", "", [], {}):
            with self.assertRaises(a.ErrorActualizacion):
                a.rama_canal(nombre)
        self.assertEqual(self.head(), self.base)

    def test_consulta_respaldo_validado(self):
        with self.assertRaises(a.ErrorActualizacion):
            a.estado(self.pi, canal="respaldo")
        with patch.object(a, "COMMIT_RESPALDO", self.base):
            a.actualizar(self.config, self.pi)
            d = a.estado(self.pi, canal="respaldo")
            self.assertEqual(d["version_nueva"], "0.207.0")
            self.assertTrue(d["hay_nueva"])
            self.assertEqual(self.head(), self.stable)

    def test_fallo_candidato_no_toca_instalacion(self):
        with patch.object(a, "_probar", return_value="error simulado"):
            with self.assertRaises(a.ErrorActualizacion):
                a.actualizar(self.config, self.pi, a.BETA)
        self.assertEqual(self.head(), self.base)
        self.assertEqual(git(self.pi, "branch", "--show-current"), "main")
        self.assertEqual(git(self.pi, "status", "--porcelain"), "")
        self.assertEqual(len(git(self.pi, "worktree", "list").splitlines()), 1)

    def test_cambios_locales(self):
        p = self.pi / "goa/__init__.py"
        p.write_text("NO PISAR")
        with self.assertRaises(a.ErrorActualizacion):
            a.actualizar(self.config, self.pi)
        self.assertEqual(p.read_text(), "NO PISAR")
        self.assertEqual(self.head(), self.base)

    def test_respaldo_fijo(self):
        a.actualizar(self.config, self.pi, a.BETA)
        with self.assertRaises(a.ErrorActualizacion):
            a.restaurar_respaldo(self.config, self.pi)
        self.assertEqual(self.head(), self.beta)
        with patch.object(a, "COMMIT_RESPALDO", self.base):
            a.restaurar_respaldo(self.config, self.pi)
        self.assertEqual(self.head(), self.base)
        a.actualizar(self.config, self.pi)
        self.assertEqual(self.head(), self.stable)

    def test_bloqueo(self):
        with a._bloqueo(self.pi):
            with self.assertRaises(a.ErrorActualizacion):
                a.actualizar(self.config, self.pi)
        self.assertEqual(self.head(), self.base)

    def test_marca_cli(self):
        res = a.actualizar(self.config, self.pi)
        a._marca_cli(self.pi, res)
        marca = json.loads((self.pi / ".actualizacion.json").read_text())
        self.assertEqual(marca["antes"], self.base)
        self.assertEqual(marca["version_nueva"], "0.208.0")
        self.assertEqual(marca["intentos"], 0)

    def test_ir_a(self):
        a.actualizar(self.config, self.pi)
        a.ir_a(self.config, self.base[:8], self.pi)
        self.assertEqual(self.head(), self.base)
        a.ir_a(self.config, self.stable, self.pi)
        self.assertEqual(git(self.pi, "branch", "--show-current"), "main")

    def test_divergencia(self):
        git(self.pi, "config", "user.name", "Local")
        git(self.pi, "config", "user.email", "local@example.invalid")
        (self.pi / "local.txt").write_text("commit propio")
        git(self.pi, "add", ".")
        git(self.pi, "commit", "-m", "local")
        local = self.head()
        with self.assertRaises(a.ErrorActualizacion):
            a.actualizar(self.config, self.pi)
        self.assertEqual(self.head(), local)
        self.assertEqual((self.pi / "local.txt").read_text(), "commit propio")


if __name__ == "__main__":
    unittest.main()
