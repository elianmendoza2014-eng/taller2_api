from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.errors import DuplicateKeyError

from database import get_usuarios_collection
from schemas import LoginRequest, TokenResponse, UsuarioCreate, UsuarioOut
from security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


def _build_token_response(user_doc: dict) -> TokenResponse:
    usuario = UsuarioOut(
        id=str(user_doc["_id"]),
        username=user_doc["username"],
        rol=user_doc["rol"],
    )
    token = create_access_token(
        {
            "sub": usuario.id,
            "username": usuario.username,
            "rol": usuario.rol,
        }
    )
    return TokenResponse(access_token=token, usuario=usuario)


async def _authenticate_user(username: str, password: str) -> dict:
    usuarios_col = get_usuarios_collection()
    user_doc = await usuarios_col.find_one({"username": username.strip()})
    if not user_doc or not verify_password(password, user_doc["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_doc


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UsuarioCreate):
    """Registra un nuevo usuario ('cliente' o 'admin') y devuelve su JWT."""
    usuarios_col = get_usuarios_collection()
    username = payload.username.strip()

    existing = await usuarios_col.find_one({"username": username})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El nombre de usuario '{username}' ya está registrado.",
        )

    new_user = {
        "username": username,
        "password_hash": hash_password(payload.password),
        "rol": payload.rol,
    }

    try:
        result = await usuarios_col.insert_one(new_user)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El nombre de usuario '{username}' ya está registrado.",
        ) from exc

    new_user["_id"] = result.inserted_id
    return _build_token_response(new_user)


@router.post("/login", response_model=TokenResponse)
async def login_json(payload: LoginRequest):
    """Inicia sesión enviando JSON {username, password} y devuelve un JWT."""
    user_doc = await _authenticate_user(payload.username, payload.password)
    return _build_token_response(user_doc)


@router.post("/token", response_model=TokenResponse)
async def login_oauth2_form(form_data: OAuth2PasswordRequestForm = Depends()):
    """Endpoint OAuth2 compatible con el botón 'Authorize' de Swagger UI."""
    user_doc = await _authenticate_user(form_data.username, form_data.password)
    return _build_token_response(user_doc)


@router.get("/me", response_model=UsuarioOut)
async def get_me(current_user: UsuarioOut = Depends(get_current_user)):
    """Devuelve los datos del usuario autenticado por JWT."""
    return current_user
