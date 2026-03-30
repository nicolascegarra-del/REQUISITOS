# DataScope

SaaS de gestión de requisitos de proyectos de datos.
Permite a analistas crear, versionar y compartir documentos de requisitos con clientes, con generación asistida por IA.

## Requisitos previos

- Docker 24+ y Docker Compose v2
- Node.js 20+ (solo para desarrollo local sin Docker)
- Python 3.11+ (solo para desarrollo local sin Docker)

## Instalación y arranque local

```bash
# 1. Clonar el repositorio
git clone https://github.com/klyp/datascope.git
cd datascope

# 2. Copiar variables de entorno y rellenar los valores
cp .env.example .env

# 3. Levantar todos los servicios
docker-compose up --build

# La app estará disponible en:
# - Frontend:   http://localhost:3000
# - Backend API: http://localhost:8000
# - API Docs:   http://localhost:8000/docs
# - MinIO:      http://localhost:9001
```

## Variables de entorno necesarias

Ver `.env.example` — todas las variables están documentadas con comentarios.

Variables **obligatorias** para que la app funcione:
- `APP_SECRET_KEY` — clave secreta de la app
- `JWT_SECRET_KEY` — clave para firmar JWT
- `FERNET_KEY` — clave para cifrado de datos sensibles
- `SUPERADMIN_EMAIL` y `SUPERADMIN_PASSWORD` — credenciales del superadmin inicial
- `ANTHROPIC_API_KEY` — para generación de documentos con IA
- `STRIPE_SECRET_KEY` y `STRIPE_WEBHOOK_SECRET` — para pagos

## Estructura del proyecto

```
datascope/
├── backend/          # FastAPI + SQLAlchemy + Celery
├── frontend/         # Next.js 15 App Router
├── docker-compose.yml
├── docker-compose.prod.yml
├── .env.example
└── PROGRESS.md       # Estado del desarrollo
```

## Comandos útiles

```bash
# Levantar en desarrollo (con hot-reload)
docker-compose up

# Rebuild completo
docker-compose up --build

# Ver logs de un servicio
docker-compose logs -f backend

# Ejecutar migraciones
docker-compose exec backend alembic upgrade head

# Ejecutar tests backend
docker-compose exec backend pytest

# Acceder a psql
docker-compose exec db psql -U datascope -d datascope

# Acceder a Redis CLI
docker-compose exec redis redis-cli
```

## Deploy

El despliegue se hace via Coolify sobre VPS Contabo.
Ver `.env.example` sección "Por entorno" para las variables de producción.

```bash
# Build de producción
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## Contacto / equipo

Klyp — [klyp.es](https://klyp.es)
