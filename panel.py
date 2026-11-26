"""
Prosty panel we Flasku - klient, który korzysta z naszego REST API (FastAPI).

Działanie:
    1. Flask loguje się do API (POST /token) i dostaje token JWT.
    2. Strona "/" pokazuje listę klientów (GET /clients).
    3. Formularz dodaje klienta (POST /clients); błędy walidacji z API
       są wyświetlane na stronie.

Uruchomienie:  python panel.py   ->   http://127.0.0.1:5000
"""

import os

import requests
from flask import Flask, redirect, render_template_string, request

API_URL = os.getenv("API_URL", "https://127.0.0.1:8443")
# Lokalny certyfikat jest self-signed, więc weryfikujemy go plikiem cert.pem.
# Na Azure (prawdziwy certyfikat) ustawiamy VERIFY=true.
VERIFY = os.getenv("VERIFY", "cert.pem")
VERIFY = True if VERIFY == "true" else VERIFY

app = Flask(__name__)


def token() -> str:
    """Pobiera token JWT z API."""
    r = requests.post(f"{API_URL}/token",
                      json={"username": "admin", "password": "admin123"},
                      verify=VERIFY, timeout=10)
    r.raise_for_status()
    return r.json()["access_token"]


# Szablon HTML trzymamy w kodzie, żeby całość była w jednym pliku.
PAGE = """
<h1>Klienci sklepu</h1>
{% if error %}<p style="color:red">{{ error }}</p>{% endif %}
<table border=1 cellpadding=4>
  <tr><th>ID</th><th>Imię</th><th>Nazwisko</th><th>E-mail</th><th>Telefon</th></tr>
  {% for c in clients %}
  <tr><td>{{c.id}}</td><td>{{c.first_name}}</td><td>{{c.last_name}}</td>
      <td>{{c.email}}</td><td>{{c.phone}}</td></tr>
  {% endfor %}
</table>
<h2>Dodaj klienta</h2>
<form method=post action="/add">
  <input name=first_name placeholder="Imię">
  <input name=last_name placeholder="Nazwisko">
  <input name=email placeholder="E-mail">
  <input name=phone placeholder="Telefon">
  <button>Dodaj</button>
</form>
"""


@app.get("/")
def index():
    """Wyświetla listę klientów pobraną z API."""
    h = {"Authorization": f"Bearer {token()}"}
    clients = requests.get(f"{API_URL}/clients", headers=h, verify=VERIFY, timeout=10).json()
    return render_template_string(PAGE, clients=clients, error=request.args.get("error"))


@app.post("/add")
def add():
    """Przekazuje dane z formularza do API; pokazuje ewentualny błąd walidacji."""
    h = {"Authorization": f"Bearer {token()}"}
    r = requests.post(f"{API_URL}/clients", json=request.form.to_dict(),
                      headers=h, verify=VERIFY, timeout=10)
    if r.status_code != 201:
        return redirect(f"/?error=Błąd {r.status_code}: {r.text[:200]}")
    return redirect("/")


if __name__ == "__main__":
    app.run(port=5000)
