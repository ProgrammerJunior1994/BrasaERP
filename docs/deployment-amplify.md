# Despliegue estático en S3, CloudFront o Amplify

El frontend es una SPA de React/Vite con rutas del lado del cliente. El build
produce archivos estáticos en `dist/`, que pueden servirse desde S3/CloudFront o
AWS Amplify Hosting. FastAPI y PostgreSQL se despliegan por separado.

## Generar y subir el sitio

1. Despliega el backend FastAPI y prepara la base PostgreSQL como se describe
   en [backend/README.md](../backend/README.md).
2. Define `VITE_API_URL` con la URL HTTPS pública del backend antes de compilar.
3. Ejecuta `npm ci` y `npm run build`.
4. Sube el contenido de `dist/` a S3 o conecta el repositorio a Amplify usando
   [amplify.yml](../amplify.yml).
5. Configura el hosting para que las rutas desconocidas respondan con
   `/index.html` y código HTTP 200.

## Variables de entorno

| Variable | Dónde | Uso |
| --- | --- | --- |
| `VITE_API_URL` | Build del frontend | URL pública HTTPS de FastAPI |
| `DATABASE_URL` | Backend solamente | Conexión privada a PostgreSQL |
| `JWT_SECRET_KEY` | Backend solamente | Firma de sesiones |
| `FRONTEND_ORIGINS` | Backend solamente | Lista de orígenes permitidos por CORS |

Las variables `VITE_*` se incorporan al bundle y son visibles en el navegador.
No incluyas contraseñas de base de datos, claves JWT ni credenciales SMTP en
variables del frontend.

## Base de datos

Inicializa una base nueva con los scripts `backend/sql/create_database.sql` y
`backend/sql/schema.sql`. Los scripts crean el esquema, pero no importan datos
que existieran previamente en otro servicio. No expongas PostgreSQL al público;
solo la API debe conectarse a la base.

## Validación local

```powershell
npm ci
$env:VITE_API_URL = "http://127.0.0.1:8000"
npm run build
```

El directorio listo para publicar es `dist/`. Para probarlo localmente, ejecuta
`npm run preview`.
