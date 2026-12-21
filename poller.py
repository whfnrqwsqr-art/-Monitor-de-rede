"""Coletor de ping assíncrono. Dimensionado para ~1000 dispositivos a cada 30 s."""
import asyncio
import logging
import os
import time

from icmplib import async_multiping

from . import db

log = logging.getLogger("poller")

INTERVAL = float(os.environ.get("MONITOR_INTERVAL", "30"))        # segundos entre ciclos
PING_COUNT = int(os.environ.get("MONITOR_PING_COUNT", "3"))       # pacotes por host
PING_TIMEOUT = float(os.environ.get("MONITOR_PING_TIMEOUT", "1"))  # segundos por pacote
WARN_RTT_MS = float(os.environ.get("MONITOR_WARN_RTT", "100"))    # latência que vira "atenção"
DOWN_AFTER = int(os.environ.get("MONITOR_DOWN_AFTER", "2"))       # ciclos sem resposta até "fora"
CONCURRENCY = int(os.environ.get("MONITOR_CONCURRENCY", "200"))   # pings simultâneos
PRIVILEGED = os.environ.get("MONITOR_PRIVILEGED", "1") == "1"     # 1 = raw socket (root)
HISTORY_DAYS = float(os.environ.get("MONITOR_HISTORY_DAYS", "7"))


class Poller:
    def __init__(self, broadcast):
        self.broadcast = broadcast
        self.fails: dict[int, int] = {}
        self.states: dict[int, str] = {}

    async def run(self) -> None:
        for d in db.list_devices():
            self.states[d["id"]] = d["state"]
        last_prune = 0.0
        while True:
            started = time.monotonic()
            try:
                await self.cycle()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Falha no ciclo de coleta")
            if time.time() - last_prune > 3600:
                await asyncio.to_thread(db.prune_history, time.time() - HISTORY_DAYS * 86400)
                last_prune = time.time()
            elapsed = time.monotonic() - started
            await asyncio.sleep(max(1.0, INTERVAL - elapsed))

    async def cycle(self) -> None:
        devices = [d for d in db.list_devices() if d["enabled"]]
        if not devices:
            return
        addresses = sorted({d["address"] for d in devices})
        hosts = await async_multiping(
            addresses,
            count=PING_COUNT,
            interval=0.2,
            timeout=PING_TIMEOUT,
            concurrent_tasks=CONCURRENCY,
            privileged=PRIVILEGED,
        )
        # async_multiping devolve os resultados na mesma ordem dos endereços.
        by_address = dict(zip(addresses, hosts))

        now = time.time()
        items, changes = [], []
        for d in devices:
            dev_id = d["id"]
            host = by_address.get(d["address"])
            previous = self.states.get(dev_id, "unknown")

            if host is not None and host.is_alive:
                self.fails[dev_id] = 0
                rtt = round(host.avg_rtt, 1)
                loss = host.packet_loss
                state = "warn" if (loss > 0 or rtt >= WARN_RTT_MS) else "up"
            else:
                fails = self.fails.get(dev_id, 0) + 1
                self.fails[dev_id] = fails
                rtt, loss = None, 1.0
                # Só marca "fora" depois de DOWN_AFTER ciclos seguidos, para evitar falso alarme.
                if fails >= DOWN_AFTER or previous in ("unknown", "down"):
                    state = "down"
                else:
                    state = "warn"

            changed = state != previous
            self.states[dev_id] = state
            items.append({
                "id": dev_id,
                "state": state,
                "rtt_ms": rtt,
                "loss": loss,
                "last_check": now,
                "last_change": now if changed or not d["last_change"] else d["last_change"],
            })
            if changed:
                changes.append((d["name"], d["address"], previous, state))

        await asyncio.to_thread(db.save_results, items)
        await self.broadcast({"type": "status", "items": items})

        for name, address, old, new in changes:
            log.info("%s (%s): %s -> %s", name, address, old, new)
            # Etapa 4: disparar alertas (Telegram, e-mail, WhatsApp) aqui.
