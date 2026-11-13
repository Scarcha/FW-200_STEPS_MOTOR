"""Envío de mediciones a la API, en segundo plano y con cola en disco.

Cada medición se agrega a pendientes.jsonl. Un hilo la envía firmada con
HMAC-SHA256 y la quita de la cola solo cuando la API responde 2xx. Sin red,
reintenta con espera creciente. Si la API la rechaza (4xx), pasa a
rechazados.jsonl para no trabar la cola.
"""
import hashlib
import hmac
import json
import logging
import os
import threading
import time

import requests

log = logging.getLogger("folara.envio")


def firmar(secreto: str, cuerpo: bytes) -> dict:
    ts = str(int(time.time()))
    firma = hmac.new(secreto.encode(), ts.encode() + b"." + cuerpo, hashlib.sha256).hexdigest()
    return {"Content-Type": "application/json", "X-Timestamp": ts, "X-Signature": firma}


class Cola:
    """Archivo JSONL; una medición por línea."""

    def __init__(self, ruta: str):
        self.ruta = ruta
        self._lock = threading.Lock()
        self._n = len(self._lineas())

    def agregar(self, registro: dict):
        with self._lock, open(self.ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
            self._n += 1

    def _lineas(self):
        try:
            with open(self.ruta, encoding="utf-8") as f:
                return [l for l in f if l.strip()]
        except FileNotFoundError:
            return []

    def primero(self):
        with self._lock:
            lineas = self._lineas()
        return json.loads(lineas[0]) if lineas else None

    def quitar_primero(self):
        with self._lock:
            lineas = self._lineas()[1:]
            tmp = self.ruta + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.writelines(lineas)
            os.replace(tmp, self.ruta)
            self._n = len(lineas)

    def __len__(self):
        return self._n


class Enviador(threading.Thread):
    def __init__(self, cfg_api: dict, carpeta: str):
        super().__init__(name="envio", daemon=True)
        self.url = os.environ.get("MEASUREMENTS_API_URL")
        self.secreto = os.environ.get("HMAC_SECRET")
        self.timeout = cfg_api["timeout_s"]
        self.espera_min = cfg_api["reintento_min_s"]
        self.espera_max = cfg_api["reintento_max_s"]
        self.cola = Cola(os.path.join(carpeta, "pendientes.jsonl"))
        self.rechazados = Cola(os.path.join(carpeta, "rechazados.jsonl"))
        self._despertar = threading.Event()
        self._fin = threading.Event()
        self.ultimo_error = None
        self.configurado = bool(self.url and self.secreto)
        if not self.configurado:
            log.warning("Falta MEASUREMENTS_API_URL o HMAC_SECRET: las mediciones quedan en cola sin enviar")

    def encolar(self, payload: dict):
        self.cola.agregar(payload)
        self._despertar.set()

    @property
    def pendientes(self) -> int:
        return len(self.cola)

    def cerrar(self):
        self._fin.set()
        self._despertar.set()

    def run(self):
        if not self.configurado:
            return
        espera = self.espera_min
        while not self._fin.is_set():
            registro = self.cola.primero()
            if registro is None:
                self._despertar.wait()
                self._despertar.clear()
                continue
            resultado = self._enviar(registro)
            if resultado == "ok":
                self.cola.quitar_primero()
                self.ultimo_error = None
                espera = self.espera_min
            elif resultado == "rechazado":
                self.rechazados.agregar(registro)
                self.cola.quitar_primero()
            else:
                self._despertar.wait(espera)
                self._despertar.clear()
                espera = min(espera * 2, self.espera_max)

    def _enviar(self, registro: dict) -> str:
        cuerpo = json.dumps(registro, separators=(",", ":")).encode()
        try:
            r = requests.post(self.url, data=cuerpo, headers=firmar(self.secreto, cuerpo),
                              timeout=self.timeout)
        except requests.RequestException as e:
            self.ultimo_error = f"sin conexion ({type(e).__name__})"
            log.info("Envío falló, se reintenta: %s", e)
            return "reintentar"
        if 200 <= r.status_code < 300:
            log.info("Medición enviada: %s", registro)
            return "ok"
        self.ultimo_error = f"HTTP {r.status_code}"
        if 400 <= r.status_code < 500 and r.status_code not in (408, 429):
            log.error("API rechazó la medición (%s): %s | %s", r.status_code, r.text[:300], registro)
            return "rechazado"
        log.warning("API respondió %s, se reintenta", r.status_code)
        return "reintentar"
