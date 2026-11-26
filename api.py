"""
REST API do zarządzania bazą klientów sklepu internetowego (FastAPI).

Endpointy:
    POST /token     - logowanie, zwraca token JWT
    GET  /clients   - lista klientów          (wymaga tokenu)
    POST /clients   - dodanie nowego klienta  (wymaga tokenu)

Bezpieczeństwo:
    - HTTPS/TLS   - serwer uruchamiany z certyfikatem (patrz README)
    - JWT         - każde żądanie do /clients musi mieć nagłówek
                    "Authorization: Bearer <token>"
    - bcrypt      - hasła przechowywane wyłącznie jako hash
    - Pydantic    - walidacja danych wejściowych (e-mail, telefon, długości pól)
"""

import os
import re
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field, field_validator

# ---------------------------------------------------------------------------
# 1. Konfiguracja
# ---------------------------------------------------------------------------
# Sekret do podpisywania tokenów czytamy ze zmiennej środowiskowej,
# żeby nie trzymać go w kodzie (na Azure ustawimy go w "Configuration").
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-zmien-mnie-na-produkcji-123456")
ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 30

app = FastAPI(title="Sklep - baza klientów")

# ---------------------------------------------------------------------------
# 2. "Baza danych" w pamięci
# ---------------------------------------------------------------------------
# Użytkownicy systemu (pracownicy sklepu). Hasło zapisane jako hash bcrypt,
# nigdy w postaci jawnej.
USERS = {
    "admin": bcrypt.hashpw(b"admin123", bcrypt.gensalt()),
}

# Lista klientów sklepu - prosty słownik {id: dane}.
CLIENTS: dict[int, dict] = {}
_next_id = 1


# ---------------------------------------------------------------------------
# 3. Modele danych + walidacja wejścia (Pydantic)
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    """Dane logowania."""
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=100)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ClientIn(BaseModel):
    """Dane nowego klienta - Pydantic automatycznie odrzuci błędne dane (HTTP 422)."""
    first_name: str = Field(min_length=2, max_length=50)
    last_name: str = Field(min_length=2, max_length=50)
    email: EmailStr                                   # poprawny format e-mail
    phone: str = Field(min_length=9, max_length=15)

    @field_validator("first_name", "last_name")
    @classmethod
    def only_letters(cls, v: str) -> str:
        # Imię/nazwisko: tylko litery (także polskie), spacja i myślnik.
        if not re.fullmatch(r"[A-Za-zĄąĆćĘęŁłŃńÓóŚśŹźŻż \-]+", v):
            raise ValueError("dozwolone tylko litery, spacja i '-'")
        return v.strip()

    @field_validator("phone")
    @classmethod
    def phone_format(cls, v: str) -> str:
        # Telefon: opcjonalny '+' i 9-14 cyfr.
        if not re.fullmatch(r"\+?\d{9,14}", v):
            raise ValueError("telefon: 9-14 cyfr, opcjonalnie z '+' na początku")
        return v


class ClientOut(ClientIn):
    id: int


# ---------------------------------------------------------------------------
# 4. Obsługa tokenów JWT
# ---------------------------------------------------------------------------
bearer = HTTPBearer(auto_error=False)


def create_token(username: str) -> str:
    """Tworzy podpisany token JWT z czasem wygaśnięcia."""
    payload = {
        "sub": username,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    """Zależność FastAPI: sprawdza token z nagłówka Authorization.
    Brak tokenu / zły podpis / token wygasły -> HTTP 401."""
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Brak tokenu")
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token wygasł")
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Nieprawidłowy token")
    return payload["sub"]


# ---------------------------------------------------------------------------
# 5. Endpointy
# ---------------------------------------------------------------------------
@app.post("/token", response_model=TokenResponse)
def login(data: LoginRequest):
    """Logowanie: sprawdza hasło (bcrypt) i zwraca token JWT."""
    hashed = USERS.get(data.username)
    if not hashed or not bcrypt.checkpw(data.password.encode(), hashed):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Zły login lub hasło")
    return TokenResponse(access_token=create_token(data.username))


@app.get("/clients", response_model=list[ClientOut])
def list_clients(user: str = Depends(get_current_user)):
    """Zwraca listę wszystkich klientów (tylko dla zalogowanych)."""
    return [{"id": cid, **c} for cid, c in CLIENTS.items()]


@app.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def add_client(client: ClientIn, user: str = Depends(get_current_user)):
    """Dodaje klienta. Dane są już zwalidowane przez model ClientIn."""
    global _next_id
    # Blokada duplikatów po adresie e-mail.
    if any(c["email"] == client.email for c in CLIENTS.values()):
        raise HTTPException(status.HTTP_409_CONFLICT, "Klient z tym e-mailem już istnieje")
    CLIENTS[_next_id] = client.model_dump()
    _next_id += 1
    return {"id": _next_id - 1, **CLIENTS[_next_id - 1]}
