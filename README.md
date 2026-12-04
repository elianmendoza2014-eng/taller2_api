# TechGear — Sistema Híbrido de Compra/Venta de Hardware

Arquitectura desacoplada en Python compuesta por un microservicio REST con **FastAPI + MongoDB Atlas** (`taller2_api`) y un frontend **Django MVT + TailwindCSS** (`techgear_web`) que consume 100% la API mediante `httpx` (sin ORM de Django para productos ni pedidos).

---

## Enlaces de Despliegue en Producción

| Servicio | Plataforma | Enlace |
| :--- | :--- | :--- |
| **Frontend Web (Django MVT)** | **Vercel** | https://techgear-web-ten.vercel.app/ |
| **Backend API (FastAPI)** | **Render** | https://taller2-api-id2p.onrender.com |
| **Documentación Swagger UI** | **Render** | https://taller2-api-id2p.onrender.com/docs |
| **Health Check API + Atlas** | **Render** | https://taller2-api-id2p.onrender.com/health |
| **Repositorio GitHub** | **GitHub** | https://github.com/elianmendoza2014-eng/taller2_api |

> **Nota (Plan Free de Render):** Si el backend en Render estuvo inactivo durante varios minutos, la primera petición puede tardar entre 20 y 50 segundos en despertar el servicio.

---

## Credenciales de Acceso (Usuarios Registrados)

| Rol | Usuario | Contraseña | Acceso |
| :--- | :--- | :--- | :--- |
| **Administrador** | `SrDupin` | `SrSirius` | Panel Admin (`/panel/`), CRUD completo de productos, carga demo y gestión de pedidos |
| **Cliente** | `SrSirius` | `SrDupin` | Catálogo, carrito de compras, creación de pedidos e historial (`/mis-pedidos/`) |

---

## Estructura del Repositorio

```text
.
├── taller2_api/                # Backend FastAPI + MongoDB Atlas (Motor)
│   ├── .env.example
│   ├── requirements.txt
│   ├── config.py
│   ├── database.py
│   ├── schemas.py
│   ├── security.py
│   ├── main.py
│   └── routers/
│       ├── auth.py             # Registro, Login JWT, /me
│       ├── productos.py        # CRUD completo + /seed demo
│       └── pedidos.py          # Creación con validación de stock y lectura
└── techgear_web/               # Frontend Django MVT (Tema Oscuro Gamer/Tech)
    ├── .env.example
    ├── requirements.txt
    ├── vercel.json             # Configuración de despliegue Python/WSGI en Vercel
    ├── manage.py
    ├── techgear_web/           # Configuración Django (sesiones en cookies firmadas)
    └── core/                   # Cliente httpx, vistas y templates HTML
```

---

## 1. Configuración de MongoDB Atlas

1. Ingresa a [MongoDB Atlas](https://cloud.mongodb.com/) y crea un clúster gratuito (M0).
2. En **Database Access**, crea un usuario con permisos de lectura y escritura.
3. En **Network Access**, añade tu IP actual (o `0.0.0.0/0` para despliegues en la nube como Render).
4. En **Clusters → Connect → Drivers**, copia la cadena `mongodb+srv://...`.
5. Copia el archivo de ejemplo y pega tu URI real:

```powershell
Copy-Item taller2_api\.env.example taller2_api\.env
Copy-Item techgear_web\.env.example techgear_web\.env
```

Edita `taller2_api/.env`:

```env
MONGODB_URI=mongodb+srv://<usuario>:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority&appName=TechGear
MONGODB_DB_NAME=techgear_db
JWT_SECRET_KEY=tu-clave-secreta-segura
```

---

## 2. Instalación de Dependencias (Local)

### Backend (`taller2_api`)

```powershell
cd taller2_api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Frontend (`techgear_web`)

En otra terminal:

```powershell
cd techgear_web
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

---

## 3. Ejecución en Paralelo (Local)

Abre **dos terminales** simultáneas:

### Terminal 1 — API FastAPI (puerto `8000`)

```powershell
cd taller2_api
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

- API Root: `http://127.0.0.1:8000/`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`

### Terminal 2 — Web Django (puerto `8001`)

```powershell
cd techgear_web
.\.venv\Scripts\Activate.ps1
python manage.py runserver 127.0.0.1:8001
```

- Tienda Web: `http://127.0.0.1:8001/`

> **Nota:** `techgear_web` almacena el JWT y el carrito en sesiones firmadas (`signed_cookies`), por lo que no requiere ejecutar `migrate` para funcionar.

---

## 4. Endpoints Principales de la API (`taller2_api`)

| Método | Ruta | Acceso | Descripción |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Público | Registra usuario (`cliente` o `admin`) y devuelve JWT |
| `POST` | `/api/auth/login` | Público | Login JSON (`username`, `password`) → JWT |
| `POST` | `/api/auth/token` | Público | Login OAuth2 Form (botón **Authorize** en Swagger) |
| `GET` | `/api/auth/me` | JWT | Perfil del usuario autenticado |
| `GET` | `/api/productos` | Público | Lista productos (filtros opcionales `?categoria=` y `?q=`) |
| `GET` | `/api/productos/{id}` | Público | Detalle de un producto |
| `POST` | `/api/productos` | Admin | Crea un producto en MongoDB Atlas |
| `PUT` | `/api/productos/{id}` | Admin | Actualiza un producto |
| `DELETE` | `/api/productos/{id}` | Admin | Elimina un producto |
| `POST` | `/api/productos/seed` | Admin | Carga 8 productos de hardware de prueba |
| `POST` | `/api/pedidos` | JWT | Crea pedido, calcula total y descuenta stock |
| `GET` | `/api/pedidos` | JWT | Lista pedidos propios (`cliente`) o todos (`admin`) |
| `PATCH` | `/api/pedidos/{id}/estado` | Admin | Cambia el estado de un pedido |
