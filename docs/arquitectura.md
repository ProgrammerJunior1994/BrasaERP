# Brasa ERP — documentación técnica

## Arquitectura

```text
React / Vite SPA
 ├── Contexto ERP y TanStack Query
 ├── FastAPI: autenticación JWT y API de los módulos
 └── PostgreSQL propio
     ├── cuentas, restaurantes, sucursales y roles
     ├── comandas y pagos
     └── productos, movimientos de inventario y clientes
```

El navegador se comunica únicamente con FastAPI mediante `VITE_API_URL`. La
conexión PostgreSQL y la clave JWT permanecen en el servidor. La API autentica
con tokens Bearer firmados y filtra los registros por usuario y sucursal.

El build de publicación produce la SPA en `dist/`. El API FastAPI y PostgreSQL
se despliegan por separado; en producción la API debe usar HTTPS y la base de
datos no debe exponerse directamente a Internet.

## Modelo de datos

- `app_users`: correo único, nombre visible y hash scrypt de contraseña.
- `restaurants`, `branches`, `user_roles`: restaurante y sucursal inicial de
  cada cuenta; el alta asigna el rol `owner`.
- `orders`, `payments`: artículos JSON, estado de operación y registro manual
  del método e importe de pago.
- `products`, `stock_movements`: catálogo persistente e historial de ajustes
  auditables.
- `clients`: clientes asociados a la cuenta.
- `password_reset_tokens`: tokens de recuperación de un solo uso, almacenados
  como hash y con caducidad.

`backend/sql/schema.sql` crea este esquema en PostgreSQL. El script inicializa
una base vacía. La interfaz conserva productos de catálogo, mesas y
estadísticas ficticias como datos de demostración y no los presenta como
registros persistidos.

## Seguridad y configuración

- La base solo es accesible desde el backend; no se incluye `DATABASE_URL` en
  variables `VITE_*`.
- Las contraseñas se hashean con scrypt; el servidor firma JWT con
  `JWT_SECRET_KEY` y limita su duración con `ACCESS_TOKEN_TTL_MINUTES`.
- El backend limita las consultas a la sucursal asociada a la sesión.
- Los pagos son registros manuales, no realizan cargos bancarios.
- Las solicitudes de recuperación requieren SMTP configurado; los tokens
  vencen a los 30 minutos y no se almacenan en texto claro.
- Configura `FRONTEND_ORIGINS` con los dominios permitidos. En producción usa
  HTTPS y secretos únicos.

## API

- Cuenta y sesión: `POST /auth/register`, `POST /auth/login`, `GET /auth/me`.
- Perfil y credenciales: `PATCH /auth/profile`, `PATCH /auth/password`,
  `POST /auth/password-reset/request` y
  `POST /auth/password-reset/confirm`.
- Comandas: `GET/POST /api/orders`,
  `POST /api/orders/{id}/advance`,
  `POST /api/orders/{id}/payment` y `POST /api/orders/{id}/cancel`.
- Inventario: endpoints CRUD en `/api/products` e historial en
  `/api/products/{id}/stock-movements`.
- Clientes: endpoints CRUD en `/api/clients`.
- Salud de conexión: `GET /health`.

Los detalles de instalación, variables y pruebas están en
[backend/README.md](../backend/README.md).
