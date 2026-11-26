# Sklep – baza klientów (FastAPI + Flask)

## Pliki
- `api.py` – REST API (FastAPI): `POST /token`, `GET /clients`, `POST /clients`
- `panel.py` – panel WWW we Flasku, korzysta z API
- `test_api.py` – testy pytest (każde żądanie + przypadki błędne)

## Bezpieczeństwo
- **HTTPS/TLS** – uvicorn z certyfikatem (`cert.pem`/`key.pem`); zwykłe HTTP jest odrzucane
- **JWT** – token z `/token`, ważny 30 min, wymagany w nagłówku `Authorization: Bearer ...`
- **bcrypt** – hasła przechowywane jako hash
- **Walidacja** – Pydantic: format e-mail, telefon (9–14 cyfr), imię/nazwisko tylko litery; błędne dane → 422

## Uruchomienie
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# certyfikat TLS (self-signed)
openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 365 \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"

# API po HTTPS  (dokumentacja: https://127.0.0.1:8443/docs)
uvicorn api:app --port 8443 --ssl-keyfile key.pem --ssl-certfile cert.pem

# panel Flask (drugi terminal) -> http://127.0.0.1:5000
python panel.py

# testy
pytest -v
```
Login testowy: `admin` / `admin123`

## Przykład (curl)
```bash
TOKEN=$(curl -s --cacert cert.pem -X POST https://127.0.0.1:8443/token \
  -H 'Content-Type: application/json' -d '{"username":"admin","password":"admin123"}' | jq -r .access_token)
curl --cacert cert.pem https://127.0.0.1:8443/clients -H "Authorization: Bearer $TOKEN"
```

## Wdrożenie na Azure (App Service)
- Adres: https://sklep-klienci-api-2611-agewctfcf4atcsa2.norwayeast-01.azurewebsites.net (dokumentacja: `/docs`)
- Plan: Free F1, Linux, Python 3.12, region Norway East (subskrypcja Azure for Students)
- TLS: certyfikat Microsoft, TLS 1.3; włączone **HTTPS Only** (HTTP → 301 na HTTPS)
- `SECRET_KEY` ustawiony jako losowa zmienna aplikacji (nie w kodzie)
- Polecenie startowe: `gunicorn -w 1 -k uvicorn.workers.UvicornWorker --bind=0.0.0.0:8000 api:app`
- Panel Flask lokalnie podłączony do Azure:
  `API_URL=https://sklep-klienci-api-2611-agewctfcf4atcsa2.norwayeast-01.azurewebsites.net VERIFY=true python panel.py`
