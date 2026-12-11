# Backend de Brasa ERP

La aplicación usa PostgreSQL propio para cuentas, autenticación, comandas,
pagos, productos, movimientos de inventario y clientes. FastAPI es la única
puerta de acceso a la base; el navegador nunca recibe `DATABASE_URL`.
Las contraseñas se guardan con scrypt y las sesiones usan JWT firmados por el
backend.

## Crear la base de datos

Con PostgreSQL instalado y el servicio iniciado, ejecuta desde la raíz del
repositorio. El primer comando se conecta a la base del sistema `postgres`; el
segundo crea las tablas en `brasa_erp`:

```powershell
psql -U postgres -d postgres -f backend/sql/create_database.sql
psql -U postgres -d brasa_erp -f backend/sql/schema.sql
```

También puedes ejecutar `create_database.sql` desde pgAdmin conectado a
`postgres`, y después `schema.sql` conectado a `brasa_erp`. Ejecuta los scripts
una sola vez sobre una base vacía.

## Configurar y ejecutar la API

Desde `backend`, crea el entorno, instala los paquetes y prepara el archivo
local de variables:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Configura `DATABASE_URL` con la contraseña del usuario PostgreSQL local y
genera `JWT_SECRET_KEY` con al menos 32 bytes aleatorios. Por ejemplo:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

No uses la clave de ejemplo en producción ni compartas `backend/.env`. Para
iniciar el backend desde esa carpeta:

```powershell
uvicorn app.main:app --reload --env-file .env
```

La API y su documentación quedan en `http://127.0.0.1:8000` y
`http://127.0.0.1:8000/docs`. `FRONTEND_ORIGINS` debe incluir los orígenes de
la SPA. La recuperación de contraseña envía correo; configura `SMTP_HOST`,
`SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` y
`FRONTEND_BASE_URL` para habilitarla.

Para conectar el frontend antes de compilar, define `VITE_API_URL` con la URL
pública de FastAPI; localmente puede ser `http://127.0.0.1:8000`. En producción
usa HTTPS y configura el backend y PostgreSQL en un servidor privado.

## Flujos disponibles

- Registro e inicio de sesión: `POST /auth/register`, `POST /auth/login`.
- Sesión, perfil y contraseña: `GET /auth/me`, `PATCH /auth/profile`,
  `PATCH /auth/password`.
- Recuperación de contraseña: `POST /auth/password-reset/request` y
  `POST /auth/password-reset/confirm`.
- Comandas: `GET/POST /api/orders`, `POST /api/orders/{id}/advance`,
  `POST /api/orders/{id}/payment` y `POST /api/orders/{id}/cancel`.
- Inventario: `GET/POST/PATCH/DELETE /api/products` y ajustes auditables en
  `/api/products/{id}/stock-movements`.
- Clientes: `GET/POST/PATCH/DELETE /api/clients`.
- `GET /health` comprueba la conexión a PostgreSQL.

El catálogo de demostración, las mesas y las estadísticas ficticias siguen
siendo datos de muestra de la interfaz; no se presentan como registros
persistidos.

## Pruebas

Desde esta carpeta, con las dependencias instaladas:

```powershell
pytest
```

Las pruebas usan SQLite temporal para verificar los contratos y no requieren
una instancia de PostgreSQL.
