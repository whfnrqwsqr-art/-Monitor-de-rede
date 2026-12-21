"""Importa dispositivos de um CSV para o monitor, pela API.

Colunas: name,address,lat,lng[,kind]
Uso:  python import_csv.py dispositivos.csv [http://localhost:8000]
"""
import csv
import json
import sys
import urllib.error
import urllib.request


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    base = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000").rstrip("/")

    ok = fail = 0
    with open(path, newline="", encoding="utf-8-sig") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            try:
                body = {
                    "name": row["name"].strip(),
                    "address": row["address"].strip(),
                    "lat": float(row["lat"]),
                    "lng": float(row["lng"]),
                    "kind": (row.get("kind") or "router").strip() or "router",
                }
            except (KeyError, ValueError) as e:
                print(f"linha {line}: dados inválidos ({e})")
                fail += 1
                continue
            req = urllib.request.Request(
                f"{base}/api/devices",
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(req, timeout=10)
                ok += 1
            except urllib.error.HTTPError as e:
                print(f"linha {line} ({body['address']}): {e.code} {e.read().decode(errors='replace')}")
                fail += 1
    print(f"Importados: {ok} · com erro: {fail}")


if __name__ == "__main__":
    main()
