"""Puertos de mentira para el mensajero: una Circuit que manda reloj con temblor, y salidas que anotan cuándo llegó
cada mensaje. Se usa con GOA_MENSAJERO_FALSO=pruebas.mensajero_falso|archivo|bpm|temblor_ms|pulsos."""

import json
import os
import random
import threading
import time

NOMBRES = (["Circuit Tracks MIDI 1 20:0"], ["Circuit Tracks MIDI 1 20:0", "FM-1 MIDI 1 24:0", "CH345 MIDI 1 28:0", "MicroFreak MIDI 1 32:0", "MC-101 MIDI 1 36:0"])


class Puertos:
    def __init__(self, archivo, bpm="142", temblor="1", pulsos="600", espera="3"):
        self.archivo, self.T, self.temblor, self.pulsos, self.espera = archivo, 60 / float(bpm) / 24, float(temblor) / 1000, int(pulsos), float(espera)
        self.log, self.ideal = [], {}

    def salida(self, nombre):
        log = self.log

        class S:
            name = nombre

            def send(self, b):
                log.append((time.perf_counter(), nombre.split()[0], list(b)))

            def close(self):
                pass
        return S()

    def entrada(self, nombre, recibe):
        class E:
            vivo = True

            def close(self):
                self.vivo = False
        e, azar = E(), random.Random(1)

        class M:
            def __init__(self, *b):
                self.b = b

            def bytes(self):
                return list(self.b)

        def toca():
            t = time.perf_counter() + 0.05
            quieto = int(self.espera / self.T)
            # Si levantaron otro mensajero con el tema andando, la Circuit sigue en lo suyo: solo manda reloj.
            marca, sigue = self.archivo + ".parte", None
            if os.path.exists(marca):
                sigue = float(open(marca).read())
                k0 = int((time.perf_counter() - sigue) / self.T) + 1
                t, quieto = sigue + k0 * self.T, -k0
            for k in range(0, quieto + self.pulsos):
                n = k - quieto
                if n == 0:
                    recibe(M(0xFA))
                    self.inicio = time.perf_counter()
                    with open(marca, "w") as f:
                        f.write(str(t))
                falta = t + azar.random() * self.temblor - time.perf_counter()
                if falta > 0:
                    time.sleep(falta)
                if n >= 0:
                    self.ideal[n] = t
                recibe(M(0xF8))
                t += self.T
            self.inicio = getattr(self, "inicio", sigue)
            self.fin = time.perf_counter()
            recibe(M(0xFC))
            time.sleep(0.5)
            with open(self.archivo, "w") as f:
                json.dump({"T": self.T, "ideal": self.ideal, "log": self.log, "inicio": self.inicio, "fin": self.fin}, f)
        threading.Thread(target=toca, daemon=True).start()
        return e
