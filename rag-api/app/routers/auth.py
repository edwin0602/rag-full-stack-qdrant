from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, EmailStr

from app.supabase_client import get_supabase, get_current_user

router = APIRouter()


# ── Schemas ──────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str

    model_config = {
        "json_schema_extra": {
            "example": {"email": "usuario@ejemplo.com", "password": "MiPassword123"}
        }
    }


class LoginRequest(BaseModel):
    email: EmailStr
    password: str

    model_config = {
        "json_schema_extra": {
            "example": {"email": "usuario@ejemplo.com", "password": "MiPassword123"}
        }
    }


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str


class UserResponse(BaseModel):
    user_id: str
    email: str


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED,
             summary="Registrar nuevo usuario")
def register(body: RegisterRequest):
    """
    Crea un nuevo usuario en Supabase Auth con email + contraseña.
    Devuelve el access_token listo para usar en el header `Authorization: Bearer <token>`.
    """
    supabase = get_supabase()
    try:
        res = supabase.auth.sign_up({"email": body.email, "password": body.password})
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not res.user:
        raise HTTPException(status_code=400, detail="No se pudo crear el usuario.")

    # Supabase puede requerir confirmación de email según la configuración del proyecto
    if not res.session:
        raise HTTPException(
            status_code=202,
            detail="Usuario creado. Revisa tu email para confirmar la cuenta antes de iniciar sesión.",
        )

    return AuthResponse(
        access_token=res.session.access_token,
        user_id=res.user.id,
        email=res.user.email,
    )


@router.post("/login", response_model=AuthResponse, summary="Iniciar sesión")
def login(body: LoginRequest):
    """
    Autentica con email + contraseña y devuelve el access_token JWT de Supabase.
    Usa este token en `Authorization: Bearer <token>` para todos los demás endpoints.
    """
    supabase = get_supabase()
    try:
        res = supabase.auth.sign_in_with_password({"email": body.email, "password": body.password})
    except Exception as e:
        raise HTTPException(status_code=401, detail="Credenciales incorrectas.")

    if not res.session:
        raise HTTPException(status_code=401, detail="No se pudo iniciar sesión.")

    return AuthResponse(
        access_token=res.session.access_token,
        user_id=res.user.id,
        email=res.user.email,
    )


@router.post("/logout", summary="Cerrar sesión")
def logout(current_user: dict = Depends(get_current_user)):
    """
    Invalida el token actual en Supabase.
    Requiere `Authorization: Bearer <token>`.
    """
    supabase = get_supabase()
    try:
        supabase.auth.sign_out()
    except Exception:
        pass  # Si falla, el token ya expiró o es inválido
    return {"message": "Sesión cerrada correctamente."}


@router.get("/me", response_model=UserResponse, summary="Info del usuario actual")
def me(current_user: dict = Depends(get_current_user)):
    """
    Devuelve los datos del usuario autenticado a partir del JWT.
    """
    return UserResponse(user_id=current_user["user_id"], email=current_user["email"])
