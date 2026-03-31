# DataScope — Plan de Pruebas Completo
**Versión:** Sprint 3 (estado actual)
**Fecha:** 2026-03-30
**Alcance:** Funcionalidad, pantallas y usabilidad de toda la aplicación

---

## Índice
1. [Prerrequisitos](#1-prerrequisitos)
2. [Flujos de Autenticación](#2-flujos-de-autenticación)
3. [Dashboard Principal](#3-dashboard-principal)
4. [Gestión de Proyectos](#4-gestión-de-proyectos)
5. [Wizard de Requisitos](#5-wizard-de-requisitos)
6. [Visor de Documento](#6-visor-de-documento)
7. [Secciones y Comentarios](#7-secciones-y-comentarios)
8. [Aprobación y Rechazo](#8-aprobación-y-rechazo)
9. [Regeneración de Documento](#9-regeneración-de-documento)
10. [Historial de Versiones](#10-historial-de-versiones)
11. [Invitación de Clientes](#11-invitación-de-clientes)
12. [Notificaciones In-App](#12-notificaciones-in-app)
13. [Archivado de Proyectos](#13-archivado-de-proyectos)
14. [Facturación y Planes](#14-facturación-y-planes)
15. [Panel de Administración](#15-panel-de-administración)
16. [Feature Gates y Límites](#16-feature-gates-y-límites)
17. [Componentes Transversales](#17-componentes-transversales)
18. [Usabilidad y Responsive](#18-usabilidad-y-responsive)
19. [Seguridad](#19-seguridad)
20. [Resumen de Estado](#20-resumen-de-estado)

---

## Formato de cada test

| Campo | Descripción |
|-------|-------------|
| **ID** | Identificador único (ej. AUTH-01) |
| **Qué se prueba** | Descripción clara |
| **Precondiciones** | Estado previo necesario |
| **Pasos** | Acciones a realizar |
| **Resultado esperado** | Qué debe ocurrir |
| **Resultado obtenido** | Rellenar al ejecutar |
| **Estado** | ⚠️ Pendiente / ✅ Pasa / ❌ Falla |

---

## 1. Prerrequisitos

Antes de ejecutar cualquier test, verificar:

- [ ] `docker-compose up -d` — todos los contenedores en estado `healthy`
- [ ] `docker-compose exec backend alembic upgrade head` — migraciones aplicadas
- [ ] MinIO accesible en `http://localhost:9001`
- [ ] Redis corriendo (`docker-compose exec redis redis-cli ping` → `PONG`)
- [ ] Celery worker corriendo (`docker-compose logs celery` → `ready`)
- [ ] `ANTHROPIC_API_KEY` configurada en `.env`
- [ ] Frontend accesible en `http://localhost:3000`
- [ ] Backend accesible en `http://localhost:8000/health` → `{"status": "ok"}`

**Datos de prueba iniciales (seed):**
- Superadmin: `admin@datascope.io` / `Admin1234!`
- Planes disponibles: Free, Pro, Business

---

## 2. Flujos de Autenticación

### AUTH-01 — Registro de nuevo usuario
| | |
|---|---|
| **Qué se prueba** | Formulario de registro crea cuenta y envía email de verificación |
| **Precondiciones** | Ninguna |
| **Pasos** | 1. Ir a `/register` · 2. Rellenar nombre, email, contraseña · 3. Enviar |
| **Resultado esperado** | Pantalla de éxito "Revisa tu email" · Email de verificación enviado (o logueado en DEBUG) |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-02 — Registro con email duplicado
| | |
|---|---|
| **Qué se prueba** | El sistema rechaza emails ya registrados |
| **Precondiciones** | AUTH-01 completado |
| **Pasos** | 1. Ir a `/register` · 2. Usar el mismo email del test anterior |
| **Resultado esperado** | Error visible: "Este email ya está registrado" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-03 — Verificación de email con token válido
| | |
|---|---|
| **Qué se prueba** | Token de verificación activa la cuenta |
| **Precondiciones** | AUTH-01 completado · Token obtenido de los logs |
| **Pasos** | 1. Abrir `/verify-email?token=<TOKEN>` |
| **Resultado esperado** | Mensaje "Email verificado" · Redirección a `/login` |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-04 — Verificación con token inválido/expirado
| | |
|---|---|
| **Qué se prueba** | Token incorrecto muestra error |
| **Precondiciones** | Ninguna |
| **Pasos** | 1. Abrir `/verify-email?token=token-invalido-123` |
| **Resultado esperado** | Mensaje de error · No se activa ninguna cuenta |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-05 — Login con email no verificado
| | |
|---|---|
| **Qué se prueba** | No se puede acceder sin verificar el email |
| **Precondiciones** | Usuario creado pero no verificado |
| **Pasos** | 1. Ir a `/login` · 2. Introducir credenciales |
| **Resultado esperado** | Error "Verifica tu email" + botón "Reenviar verificación" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-06 — Login exitoso
| | |
|---|---|
| **Qué se prueba** | Login con credenciales correctas |
| **Precondiciones** | AUTH-03 completado (cuenta verificada) |
| **Pasos** | 1. Ir a `/login` · 2. Email + contraseña · 3. Enviar |
| **Resultado esperado** | Redirección a `/dashboard` · Cookie `ds_session` creada · Access token en Zustand |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-07 — Login con credenciales incorrectas
| | |
|---|---|
| **Qué se prueba** | Error al introducir contraseña equivocada |
| **Precondiciones** | Cuenta verificada |
| **Pasos** | 1. Login con contraseña errónea |
| **Resultado esperado** | Error "Credenciales incorrectas" · Sin redirección |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-08 — Recuperación de contraseña
| | |
|---|---|
| **Qué se prueba** | Flujo forgot-password → reset-password |
| **Precondiciones** | Cuenta verificada |
| **Pasos** | 1. `/forgot-password` · 2. Introducir email · 3. Copiar token de logs · 4. `/reset-password?token=<TOKEN>` · 5. Nueva contraseña |
| **Resultado esperado** | Mensaje genérico en forgot · En reset: "Contraseña actualizada" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-09 — Protección de rutas (middleware)
| | |
|---|---|
| **Qué se prueba** | Las rutas `/dashboard/*` redirigen a `/login` sin sesión |
| **Precondiciones** | Sin sesión activa (borrar cookies) |
| **Pasos** | 1. Navegar directamente a `/dashboard/projects` |
| **Resultado esperado** | Redirección automática a `/login` |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### AUTH-10 — Cerrar sesión
| | |
|---|---|
| **Qué se prueba** | Logout limpia el estado |
| **Precondiciones** | Sesión activa |
| **Pasos** | 1. Click en "Cerrar sesión" en el sidebar |
| **Resultado esperado** | Cookie eliminada · Zustand limpio · Redirección a `/login` · Volver atrás no accede al dashboard |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 3. Dashboard Principal

### DASH-01 — Carga del dashboard
| | |
|---|---|
| **Qué se prueba** | Página de inicio muestra nombre y plan del usuario |
| **Precondiciones** | Sesión activa |
| **Pasos** | 1. Navegar a `/dashboard` |
| **Resultado esperado** | "Hola, {nombre}" · Badge del plan activo · Sin errores en consola |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### DASH-02 — Sidebar de navegación
| | |
|---|---|
| **Qué se prueba** | Todos los links del sidebar funcionan |
| **Precondiciones** | Sesión activa |
| **Pasos** | 1. Click en "Inicio" · 2. "Proyectos" · 3. "Facturación" |
| **Resultado esperado** | Cada link navega a la ruta correcta · Item activo resaltado |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### DASH-03 — Onboarding checklist visible para usuario nuevo
| | |
|---|---|
| **Qué se prueba** | Widget flotante aparece para usuarios sin onboarding completado |
| **Precondiciones** | Usuario nuevo, localStorage limpio, `onboarding_completed=false` |
| **Pasos** | 1. Login con cuenta nueva · 2. Observar esquina inferior derecha |
| **Resultado esperado** | Widget "Primeros pasos" visible · "Crea tu cuenta" marcado · Barra de progreso al 25% |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### DASH-04 — Onboarding checklist se puede descartar
| | |
|---|---|
| **Qué se prueba** | Botón X oculta el widget |
| **Precondiciones** | DASH-03 completado |
| **Pasos** | 1. Click en X del widget |
| **Resultado esperado** | Widget desaparece · No vuelve a aparecer en la misma sesión |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 4. Gestión de Proyectos

### PROJ-01 — Crear proyecto
| | |
|---|---|
| **Qué se prueba** | Formulario de creación funciona correctamente |
| **Precondiciones** | Sesión activa · Plan permite crear proyectos |
| **Pasos** | 1. `/dashboard/projects/new` · 2. Nombre: "Test Dashboard" · 3. Tipo: Dashboard · 4. Descripción · 5. Crear |
| **Resultado esperado** | Proyecto creado · Aparece en la lista · Estado: "Borrador" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### PROJ-02 — Listar proyectos
| | |
|---|---|
| **Qué se prueba** | Lista muestra los proyectos del usuario |
| **Precondiciones** | PROJ-01 completado |
| **Pasos** | 1. Navegar a `/dashboard/projects` |
| **Resultado esperado** | Card del proyecto "Test Dashboard" visible · Badge "Borrador" · Fecha de creación |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### PROJ-03 — Ver detalle de proyecto
| | |
|---|---|
| **Qué se prueba** | Página de detalle muestra info + botones de acción |
| **Precondiciones** | PROJ-01 completado |
| **Pasos** | 1. Click en el proyecto en la lista |
| **Resultado esperado** | Nombre, tipo, estado · Botones "Completar Wizard" y "Ver Documento" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### PROJ-04 — Proyecto no encontrado
| | |
|---|---|
| **Qué se prueba** | UUID inexistente muestra error |
| **Precondiciones** | Sesión activa |
| **Pasos** | 1. Navegar a `/dashboard/projects/00000000-0000-0000-0000-000000000000` |
| **Resultado esperado** | Mensaje "Proyecto no encontrado" visible |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### PROJ-05 — Toggle ver proyectos archivados
| | |
|---|---|
| **Qué se prueba** | Botón alterna entre activos y archivados |
| **Precondiciones** | Al menos un proyecto archivado |
| **Pasos** | 1. Lista de proyectos · 2. Click "Ver archivados" |
| **Resultado esperado** | Lista cambia a proyectos con badge "Archivado" · Botón cambia a "Ver activos" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 5. Wizard de Requisitos

### WIZ-01 — Acceso al wizard
| | |
|---|---|
| **Qué se prueba** | El wizard carga los pasos correctos según el tipo de proyecto |
| **Precondiciones** | Proyecto tipo "dashboard" creado |
| **Pasos** | 1. Click en "Completar Wizard" desde el detalle del proyecto |
| **Resultado esperado** | Wizard con 6 pasos · Paso 1 activo · Barra de progreso al 0% |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### WIZ-02 — Navegación entre pasos
| | |
|---|---|
| **Qué se prueba** | Botones Anterior/Siguiente navegan correctamente |
| **Precondiciones** | WIZ-01 completado |
| **Pasos** | 1. Rellenar paso 1 · 2. Click "Siguiente" · 3. Click "Anterior" |
| **Resultado esperado** | Paso 2 carga · Volver al 1 mantiene las respuestas · Barra progreso actualizada |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### WIZ-03 — Upload de imagen en paso de imágenes
| | |
|---|---|
| **Qué se prueba** | Drag & drop y click-to-upload funcionan |
| **Precondiciones** | WIZ-01, llegar al paso de imágenes (paso 6) |
| **Pasos** | 1. Arrastrar imagen JPG al área · 2. Verificar preview |
| **Resultado esperado** | Imagen subida a MinIO · Preview visible · Caption editable |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### WIZ-04 — Envío del wizard (sin imágenes)
| | |
|---|---|
| **Qué se prueba** | Submit encola la tarea Celery de generación |
| **Precondiciones** | WIZ-01 completado · ANTHROPIC_API_KEY configurada |
| **Pasos** | 1. Rellenar todos los pasos del wizard · 2. Click "Generar documento" en paso 6 |
| **Resultado esperado** | Redirección a `/document?generating=1` · Spinner de generación |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### WIZ-05 — Validación de campos obligatorios
| | |
|---|---|
| **Qué se prueba** | No se puede avanzar con campos vacíos obligatorios |
| **Precondiciones** | WIZ-01 completado |
| **Pasos** | 1. Dejar campos obligatorios en blanco · 2. Click "Siguiente" |
| **Resultado esperado** | Mensaje de error · No avanza al siguiente paso |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 6. Visor de Documento

### DOC-01 — Polling mientras se genera
| | |
|---|---|
| **Qué se prueba** | La página muestra spinner y hace polling hasta que el documento esté listo |
| **Precondiciones** | WIZ-04 completado |
| **Pasos** | 1. Observar la página `/document?generating=1` |
| **Resultado esperado** | Spinner "Generando documento..." · Cada 3s hace GET al backend · Cuando status≠draft, muestra el documento |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### DOC-02 — Documento generado — visualización de secciones
| | |
|---|---|
| **Qué se prueba** | Las 9 secciones del documento se renderizan correctamente |
| **Precondiciones** | DOC-01 completado (documento con status != draft) |
| **Pasos** | 1. Observar el documento generado |
| **Resultado esperado** | 9 secciones visibles: Resumen Ejecutivo, Objetivo, Fuentes de Datos, Especificación, Reglas de Negocio, Frecuencia/SLA, Riesgos, Criterios de Aceptación, Próximos Pasos |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### DOC-03 — Descarga de PDF
| | |
|---|---|
| **Qué se prueba** | Botón PDF abre la URL firmada del documento |
| **Precondiciones** | DOC-02 completado · Plan con pdf_export habilitado |
| **Pasos** | 1. Click en botón "PDF" |
| **Resultado esperado** | Abre nueva pestaña con el PDF del documento · URL firmada de MinIO |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### DOC-04 — PDF bloqueado en plan Free
| | |
|---|---|
| **Qué se prueba** | Gate de pdf_export dispara el modal de upgrade |
| **Precondiciones** | DOC-02 completado · Usuario en plan Free |
| **Pasos** | 1. Click en botón "PDF" |
| **Resultado esperado** | Modal UpgradeModal aparece con info sobre el plan necesario |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### DOC-05 — Sin documento generado
| | |
|---|---|
| **Qué se prueba** | Estado vacío cuando no hay documento |
| **Precondiciones** | Proyecto sin wizard completado |
| **Pasos** | 1. Navegar a `/dashboard/projects/{id}/document` |
| **Resultado esperado** | Mensaje "No hay documento generado" + link "Completar wizard" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 7. Secciones y Comentarios

### COM-01 — Estado inicial de secciones (cliente)
| | |
|---|---|
| **Qué se prueba** | Las secciones aparecen con estado "pendiente" |
| **Precondiciones** | DOC-02 completado · Usuario es el cliente del proyecto |
| **Pasos** | 1. Abrir el documento como cliente |
| **Resultado esperado** | Icono reloj (pendiente) en cada sección · Botones "Aprobar" y "Revisar" visibles |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### COM-02 — Cambiar estado de sección a "aprobado"
| | |
|---|---|
| **Qué se prueba** | Cliente puede marcar sección como aprobada |
| **Precondiciones** | COM-01 completado |
| **Pasos** | 1. Click en "Aprobar" en la primera sección |
| **Resultado esperado** | Icono cambia a check verde · PATCH enviado al backend |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### COM-03 — Cambiar estado a "necesita revisión"
| | |
|---|---|
| **Qué se prueba** | Cliente marca sección para revisión |
| **Precondiciones** | COM-01 completado |
| **Pasos** | 1. Click en "Revisar" en una sección |
| **Resultado esperado** | Icono cambia a triángulo naranja · Estado guardado en backend |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### COM-04 — Añadir comentario
| | |
|---|---|
| **Qué se prueba** | Cualquier usuario puede comentar en una sección |
| **Precondiciones** | DOC-02 completado · Sesión activa |
| **Pasos** | 1. Click en icono de comentario en una sección · 2. Escribir texto · 3. Pulsar Enter o botón enviar |
| **Resultado esperado** | Comentario aparece inmediatamente · Autor y fecha visibles · Badge con número de comentarios no resueltos |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### COM-05 — Email al otro rol al comentar
| | |
|---|---|
| **Qué se prueba** | Cliente comenta → email al analista (y viceversa) |
| **Precondiciones** | COM-04, email configurado o DEBUG mode |
| **Pasos** | 1. Cliente añade comentario · 2. Verificar logs del backend |
| **Resultado esperado** | Log "email.sent" o "email.skipped" con template `comment_added` para el analista |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### COM-06 — Editar comentario propio
| | |
|---|---|
| **Qué se prueba** | Solo el autor puede editar su propio comentario no resuelto |
| **Precondiciones** | COM-04 completado |
| **Pasos** | 1. Autor edita el comentario vía PATCH `/comments/{id}` |
| **Resultado esperado** | Contenido actualizado · Otro usuario recibe 403 al intentar editar |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### COM-07 — Resolver comentario (solo analista)
| | |
|---|---|
| **Qué se prueba** | Solo el owner/analista puede marcar comentario como resuelto |
| **Precondiciones** | COM-04 completado · Sesión del analista |
| **Pasos** | 1. Click en icono check del comentario (analista) |
| **Resultado esperado** | Comentario aparece tachado/opaco · is_resolved=true en backend · Cliente recibe 403 al intentar resolver |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### COM-08 — Filtrar comentarios por sección
| | |
|---|---|
| **Qué se prueba** | Query param ?section_key filtra correctamente |
| **Precondiciones** | Comentarios en distintas secciones |
| **Pasos** | 1. GET `/projects/{id}/documents/{doc_id}/comments?section_key=data_sources` |
| **Resultado esperado** | Solo devuelve comentarios de `data_sources` |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 8. Aprobación y Rechazo

### APR-01 — Aprobar documento (happy path)
| | |
|---|---|
| **Qué se prueba** | Cliente aprueba cuando todas las secciones están OK |
| **Precondiciones** | DOC-02 completado · Sesión del cliente · Ninguna sección en "needs_revision" |
| **Pasos** | 1. Click "Aprobar documento" · 2. Confirmar en el dialog |
| **Resultado esperado** | Status del documento cambia a "approved" · Firma digital guardada (email + IP + timestamp) · Email enviado al analista · Badge verde "Aprobado" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### APR-02 — Bloqueo de aprobación con secciones en revisión
| | |
|---|---|
| **Qué se prueba** | No se puede aprobar si hay secciones marcadas como "needs_revision" |
| **Precondiciones** | Al menos una sección con status "needs_revision" |
| **Pasos** | 1. Intentar aprobar el documento |
| **Resultado esperado** | Error 400 con mensaje indicando qué secciones bloquean · ApproveDialog muestra el error |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### APR-03 — Solo el cliente puede aprobar
| | |
|---|---|
| **Qué se prueba** | El analista recibe 403 al intentar aprobar |
| **Precondiciones** | Sesión del analista (owner) |
| **Pasos** | 1. POST `/projects/{id}/documents/{doc_id}/approve` como analista |
| **Resultado esperado** | HTTP 403 "Solo el cliente puede aprobar el documento" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### APR-04 — Rechazar documento
| | |
|---|---|
| **Qué se prueba** | Cliente rechaza con motivo |
| **Precondiciones** | DOC-02 completado · Sesión del cliente |
| **Pasos** | 1. POST `/projects/{id}/documents/{doc_id}/reject` con `{"reason": "Faltan fuentes de datos"}` |
| **Resultado esperado** | Status cambia a "rejected" · AuditLog creado · Email al analista con el motivo |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### APR-05 — Aprobación con firma visible en documento
| | |
|---|---|
| **Qué se prueba** | La firma de aprobación aparece al final del documento |
| **Precondiciones** | APR-01 completado |
| **Pasos** | 1. Ver el documento aprobado |
| **Resultado esperado** | Mensaje "Aprobado por {email} el {fecha}" visible al final |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 9. Regeneración de Documento

### REG-01 — Regenerar documento (happy path)
| | |
|---|---|
| **Qué se prueba** | Analista genera nueva versión con change_summary |
| **Precondiciones** | DOC-02 completado · Sesión del analista (owner) · Documento no en draft |
| **Pasos** | 1. Click "Regenerar" · 2. Escribir resumen de cambios · 3. Confirmar |
| **Resultado esperado** | HTTP 202 · Nueva versión creada (v2, is_current=true) · v1 marcada como is_current=false · Celery task encolada · Spinner de generación |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### REG-02 — change_summary obligatorio
| | |
|---|---|
| **Qué se prueba** | El campo change_summary no puede estar vacío |
| **Precondiciones** | Sesión del analista |
| **Pasos** | 1. Abrir RegenerateDialog · 2. Dejar campo vacío · 3. Click "Generar" |
| **Resultado esperado** | Error de validación · No se crea nueva versión |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### REG-03 — Comentarios no resueltos como contexto para Claude
| | |
|---|---|
| **Qué se prueba** | Los comentarios sin resolver se pasan a Claude en la regeneración |
| **Precondiciones** | REG-01, comentarios sin resolver en el documento anterior |
| **Pasos** | 1. Verificar logs de Celery al regenerar |
| **Resultado esperado** | Log muestra el contexto con `change_request` conteniendo los comentarios previos |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### REG-04 — Solo el analista puede regenerar
| | |
|---|---|
| **Qué se prueba** | El cliente recibe 403 al intentar regenerar |
| **Precondiciones** | Sesión del cliente |
| **Pasos** | 1. POST `/projects/{id}/documents/regenerate` como cliente |
| **Resultado esperado** | HTTP 403 |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### REG-05 — Gate de generaciones IA
| | |
|---|---|
| **Qué se prueba** | Se bloquea si el usuario alcanzó el límite mensual |
| **Precondiciones** | Usuario en plan Free con límite de generaciones agotado |
| **Pasos** | 1. Intentar regenerar |
| **Resultado esperado** | HTTP 403 con código `LIMIT_REACHED` · UpgradeModal en frontend |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 10. Historial de Versiones

### VER-01 — Timeline de versiones visible con 2+ versiones
| | |
|---|---|
| **Qué se prueba** | El panel lateral de versiones aparece cuando hay más de una |
| **Precondiciones** | REG-01 completado (v1 y v2 existen) |
| **Pasos** | 1. Abrir el visor de documento |
| **Resultado esperado** | Panel izquierdo "Versiones" visible · v2 marcada como "actual" · v1 con su estado |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### VER-02 — Seleccionar versión histórica
| | |
|---|---|
| **Qué se prueba** | Click en versión anterior muestra ese documento |
| **Precondiciones** | VER-01 completado |
| **Pasos** | 1. Click en "v1" en el timeline |
| **Resultado esperado** | Contenido del documento v1 visible · Banner amarillo "Estás viendo la versión 1 (no es la actual)" · Sin botones de acción (read-only) |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### VER-03 — Volver a la versión actual
| | |
|---|---|
| **Qué se prueba** | Link "Ver versión actual" en el banner funciona |
| **Precondiciones** | VER-02 completado |
| **Pasos** | 1. Click en "Ver versión actual" en el banner |
| **Resultado esperado** | Vuelve a mostrar v2 · Banner desaparece · Botones de acción visibles |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 11. Invitación de Clientes

### INV-01 — Analista invita a cliente existente
| | |
|---|---|
| **Qué se prueba** | Invitación a email con cuenta existente vincula directamente |
| **Precondiciones** | Proyecto creado · Usuario cliente ya registrado |
| **Pasos** | 1. POST `/invitations` con `{email: "cliente@test.com", project_id: "..."}` |
| **Resultado esperado** | HTTP 201 · `user_already_registered: true` · El proyecto ya tiene client_id asignado |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### INV-02 — Analista invita a cliente nuevo
| | |
|---|---|
| **Qué se prueba** | Invitación a email sin cuenta envía email con token |
| **Precondiciones** | Email que no existe en el sistema |
| **Pasos** | 1. POST `/invitations` con email nuevo |
| **Resultado esperado** | HTTP 201 · Token generado · Email enviado (o logueado) con link `/invite/{token}` |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### INV-03 — Verificar token de invitación (página pública)
| | |
|---|---|
| **Qué se prueba** | Página `/invite/{token}` muestra info del proyecto |
| **Precondiciones** | INV-02 completado · Token disponible |
| **Pasos** | 1. Navegar a `/invite/{TOKEN}` (sin sesión) |
| **Resultado esperado** | Nombre del proyecto e invitante visibles · Formulario de registro si no tiene cuenta |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### INV-04 — Cliente acepta invitación y crea cuenta
| | |
|---|---|
| **Qué se prueba** | Registro simplificado desde invitación crea cuenta y vincula al proyecto |
| **Precondiciones** | INV-03 completado |
| **Pasos** | 1. Rellenar nombre y contraseña · 2. Click "Crear cuenta y acceder" |
| **Resultado esperado** | Cuenta creada con role='client', email_verified=true · Proyecto tiene client_id asignado · Redirección a `/dashboard/projects/{id}/document` |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### INV-05 — Token expirado
| | |
|---|---|
| **Qué se prueba** | Token con más de 7 días muestra error |
| **Precondiciones** | Token expirado manualmente en BD |
| **Pasos** | 1. Navegar a `/invite/{TOKEN_EXPIRADO}` |
| **Resultado esperado** | Página de error "Invitación no válida o expirada" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### INV-06 — Token reutilizado
| | |
|---|---|
| **Qué se prueba** | Token ya usado no puede usarse de nuevo |
| **Precondiciones** | INV-04 completado |
| **Pasos** | 1. POST `/invitations/{token}/accept` de nuevo |
| **Resultado esperado** | HTTP 400 "Esta invitación ya fue utilizada" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 12. Notificaciones In-App

### NOT-01 — Campana visible en sidebar
| | |
|---|---|
| **Qué se prueba** | NotificationBell aparece en el header del sidebar |
| **Precondiciones** | Sesión activa |
| **Pasos** | 1. Observar el header del sidebar |
| **Resultado esperado** | Icono de campana visible · Sin badge si no hay notificaciones sin leer |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### NOT-02 — Badge con contador de no leídas
| | |
|---|---|
| **Qué se prueba** | Badge rojo muestra número de notificaciones sin leer |
| **Precondiciones** | Al menos una notificación no leída |
| **Pasos** | 1. Crear notificación en BD para el usuario · 2. Observar la campana |
| **Resultado esperado** | Badge rojo con el número correcto |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### NOT-03 — Abrir dropdown de notificaciones
| | |
|---|---|
| **Qué se prueba** | Click en campana abre el listado |
| **Precondiciones** | NOT-02 completado |
| **Pasos** | 1. Click en la campana |
| **Resultado esperado** | Dropdown con lista de notificaciones · Título, cuerpo y fecha de cada una |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### NOT-04 — Marcar notificación como leída
| | |
|---|---|
| **Qué se prueba** | Click en notificación la marca como leída |
| **Precondiciones** | NOT-03 completado |
| **Pasos** | 1. Click en una notificación del dropdown |
| **Resultado esperado** | Notificación pierde el borde azul · Badge decrementa · PATCH enviado al backend |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### NOT-05 — Marcar todas como leídas
| | |
|---|---|
| **Qué se prueba** | Botón "Marcar todas como leídas" funciona |
| **Precondiciones** | Múltiples notificaciones no leídas |
| **Pasos** | 1. Abrir dropdown · 2. Click "Marcar todas como leídas" |
| **Resultado esperado** | Todas las notificaciones sin borde azul · Badge desaparece |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### NOT-06 — SSE — notificación en tiempo real
| | |
|---|---|
| **Qué se prueba** | La campana actualiza sin recargar cuando otro usuario comenta |
| **Precondiciones** | Dos sesiones abiertas (analista en tab 1, cliente en tab 2) |
| **Pasos** | 1. Analista observa la campana · 2. Cliente añade un comentario en tab 2 |
| **Resultado esperado** | Badge en la campana del analista incrementa sin recargar la página |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### NOT-07 — Cerrar dropdown al click fuera
| | |
|---|---|
| **Qué se prueba** | Click fuera del dropdown lo cierra |
| **Precondiciones** | Dropdown abierto |
| **Pasos** | 1. Click en cualquier área fuera del dropdown |
| **Resultado esperado** | Dropdown desaparece |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 13. Archivado de Proyectos

### ARCH-01 — Archivar proyecto aprobado
| | |
|---|---|
| **Qué se prueba** | Proyecto en estado "approved" se puede archivar |
| **Precondiciones** | Proyecto con status="approved" · Sesión del analista |
| **Pasos** | 1. Ir al detalle del proyecto · 2. Click "Archivar proyecto" |
| **Resultado esperado** | Status cambia a "archived" · Botones de acción desaparecen · Texto "Este proyecto está archivado" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### ARCH-02 — Proyecto archivado no aparece en lista activa
| | |
|---|---|
| **Qué se prueba** | La lista por defecto excluye archivados |
| **Precondiciones** | ARCH-01 completado |
| **Pasos** | 1. Navegar a `/dashboard/projects` (sin toggle) |
| **Resultado esperado** | El proyecto archivado NO aparece en la lista |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### ARCH-03 — Ver proyectos archivados
| | |
|---|---|
| **Qué se prueba** | Toggle muestra solo los archivados |
| **Precondiciones** | ARCH-01 completado |
| **Pasos** | 1. Click "Ver archivados" |
| **Resultado esperado** | Proyecto archivado visible con badge gris "Archivado" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### ARCH-04 — Desarchivar proyecto
| | |
|---|---|
| **Qué se prueba** | Proyecto archivado se puede restaurar |
| **Precondiciones** | ARCH-01 completado |
| **Pasos** | 1. Abrir proyecto archivado · 2. Click "Desarchivar" |
| **Resultado esperado** | Status cambia a "closed" · Proyecto vuelve a aparecer en lista activa |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### ARCH-05 — No se puede archivar proyecto en draft/in_progress
| | |
|---|---|
| **Qué se prueba** | Solo proyectos approved/closed se pueden archivar |
| **Precondiciones** | Proyecto en status "draft" |
| **Pasos** | 1. PATCH `/projects/{id}/archive` |
| **Resultado esperado** | HTTP 400 "Solo se pueden archivar proyectos aprobados o cerrados" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 14. Facturación y Planes

### BIL-01 — Ver plan actual
| | |
|---|---|
| **Qué se prueba** | Página de billing muestra el plan activo |
| **Precondiciones** | Sesión activa |
| **Pasos** | 1. Navegar a `/dashboard/billing` |
| **Resultado esperado** | Plan actual visible · Opciones para cambiar de plan |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### BIL-02 — Checkout de Stripe
| | |
|---|---|
| **Qué se prueba** | Click en upgrade redirige a Stripe Checkout |
| **Precondiciones** | STRIPE_SECRET_KEY configurada |
| **Pasos** | 1. Click en upgrade a Pro |
| **Resultado esperado** | Redirección a `checkout.stripe.com` con los datos correctos |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### BIL-03 — Webhook de Stripe
| | |
|---|---|
| **Qué se prueba** | El webhook actualiza el plan del usuario |
| **Precondiciones** | Stripe CLI configurado para eventos locales |
| **Pasos** | 1. Completar checkout en modo test · 2. Verificar BD |
| **Resultado esperado** | User.plan_id actualizado · Subscription creada |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 15. Panel de Administración

### ADMIN-01 — Acceso solo superadmin
| | |
|---|---|
| **Qué se prueba** | Ruta `/admin` bloqueada para usuarios normales |
| **Precondiciones** | Sesión de usuario no superadmin |
| **Pasos** | 1. Navegar a `/admin` directamente |
| **Resultado esperado** | HTTP 403 o redirección · En sidebar: item "Admin" no visible |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### ADMIN-02 — Configurar email (superadmin)
| | |
|---|---|
| **Qué se prueba** | Superadmin puede guardar config de email |
| **Precondiciones** | Sesión del superadmin |
| **Pasos** | 1. `/admin` · 2. PUT `/admin/settings/email` con config de Resend |
| **Resultado esperado** | Config guardada (API key encriptada en BD) · Test de email funciona |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 16. Feature Gates y Límites

### GATE-01 — Límite de proyectos en plan Free
| | |
|---|---|
| **Qué se prueba** | No se pueden crear más proyectos del límite del plan |
| **Precondiciones** | Usuario Free con máximo de proyectos alcanzado |
| **Pasos** | 1. Intentar crear un proyecto nuevo |
| **Resultado esperado** | HTTP 403 con `{"code": "LIMIT_REACHED", "feature": "max_projects"}` · UpgradeModal en frontend |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### GATE-02 — UpgradeModal se activa automáticamente
| | |
|---|---|
| **Qué se prueba** | El api-client intercepta 403 LIMIT_REACHED y dispara el modal |
| **Precondiciones** | GATE-01 simulado |
| **Pasos** | 1. Observar el frontend al recibir 403 con código de gate |
| **Resultado esperado** | Modal con info del feature bloqueado + botón "Ver planes" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### GATE-03 — Gate de invitaciones por proyecto
| | |
|---|---|
| **Qué se prueba** | No se pueden enviar más invitaciones del límite |
| **Precondiciones** | Límite de invitados alcanzado para el proyecto |
| **Pasos** | 1. POST `/invitations` cuando ya hay {max} invitaciones |
| **Resultado esperado** | HTTP 403 con `LIMIT_REACHED` |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 17. Componentes Transversales

### UI-01 — UpgradeModal
| | |
|---|---|
| **Qué se prueba** | Modal muestra feature, plan requerido y botón |
| **Precondiciones** | Event `upgrade-required` disparado |
| **Pasos** | 1. Disparar el evento desde consola: `window.dispatchEvent(new CustomEvent('upgrade-required', {detail: {feature: 'pdf_export'}}))` |
| **Resultado esperado** | Modal visible con información del feature · Botón "Ver planes" → `/dashboard/billing` |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### UI-02 — Estados de carga consistentes
| | |
|---|---|
| **Qué se prueba** | Todas las páginas muestran estado de carga correcto |
| **Precondiciones** | Conexión lenta simulada (DevTools Network Throttling) |
| **Pasos** | 1. Navegar por todas las páginas con throttling activado |
| **Resultado esperado** | Cada página muestra texto "Cargando..." o spinner mientras espera · Sin pantallas en blanco |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### UI-03 — Estados de error consistentes
| | |
|---|---|
| **Qué se prueba** | Los errores se muestran de forma amigable |
| **Precondiciones** | Desconectar el backend |
| **Pasos** | 1. Navegar a cualquier página que haga fetch |
| **Resultado esperado** | Mensaje de error visible · Sin stack trace · Sin pantalla en blanco |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 18. Usabilidad y Responsive

### UX-01 — Navegación móvil (375px)
| | |
|---|---|
| **Qué se prueba** | La app es usable en iPhone SE |
| **Precondiciones** | DevTools → modo dispositivo → 375px |
| **Páginas a verificar** | Login, Register, Dashboard, Lista proyectos, Detalle proyecto |
| **Resultado esperado** | Sin overflow horizontal · Texto legible · Botones con área táctil suficiente (≥44px) |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### UX-02 — Navegación tablet (768px)
| | |
|---|---|
| **Qué se prueba** | La app funciona en iPad portrait |
| **Precondiciones** | DevTools → 768px |
| **Páginas a verificar** | Dashboard con sidebar, Wizard, Visor de Documento |
| **Resultado esperado** | Layout correcto · Sidebar visible o accesible |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### UX-03 — Navegación desktop (1280px)
| | |
|---|---|
| **Qué se prueba** | Layout desktop completo |
| **Precondiciones** | Ventana a 1280px |
| **Páginas a verificar** | Todas las páginas |
| **Resultado esperado** | Sidebar fijo · Contenido bien distribuido · VersionTimeline + documento en dos columnas |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### UX-04 — Flujo de onboarding completo
| | |
|---|---|
| **Qué se prueba** | Un usuario nuevo puede completar el flujo de 0 a documento generado |
| **Precondiciones** | Cuenta nueva |
| **Pasos** | 1. Registro · 2. Verificar email · 3. Login · 4. Crear proyecto · 5. Completar wizard · 6. Ver documento generado |
| **Resultado esperado** | Flujo sin fricción · Checklist avanza en cada paso · Sin errores |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### UX-05 — Tipografía y colores consistentes con Klyp
| | |
|---|---|
| **Qué se prueba** | Paleta de colores y tipografía alineadas con la guía de marca |
| **Precondiciones** | Ninguna |
| **Verificar** | Navy `#051937` en sidebar · Accent `#2E6DB4` en CTAs · Inter como fuente de cuerpo · Nunito/Inter en títulos |
| **Resultado esperado** | Consistencia visual en todas las páginas |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### UX-06 — Wizard — usabilidad del stepper
| | |
|---|---|
| **Qué se prueba** | El progreso del wizard es claro |
| **Precondiciones** | Acceso al wizard |
| **Verificar** | Barra de progreso visible · Número de paso actual/total · Botones Anterior/Siguiente accesibles |
| **Resultado esperado** | Usuario siempre sabe en qué paso está y cuántos quedan |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### UX-07 — Mensajes de confirmación antes de acciones destructivas
| | |
|---|---|
| **Qué se prueba** | Aprobar/Rechazar/Archivar piden confirmación |
| **Precondiciones** | Sesión activa con permisos |
| **Pasos** | 1. Click en "Aprobar documento" · 2. Click en "Archivar proyecto" |
| **Resultado esperado** | Dialogs de confirmación antes de ejecutar la acción · Botón "Cancelar" funciona |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 19. Seguridad

### SEC-01 — Access token no en localStorage
| | |
|---|---|
| **Qué se prueba** | El access token no se almacena en localStorage |
| **Precondiciones** | Sesión activa |
| **Pasos** | 1. DevTools → Application → Local Storage |
| **Resultado esperado** | No hay tokens JWT · Solo `ds_onboarding` si procede |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### SEC-02 — Refresh token en HttpOnly cookie
| | |
|---|---|
| **Qué se prueba** | La cookie de sesión está protegida |
| **Precondiciones** | Sesión activa |
| **Pasos** | 1. DevTools → Application → Cookies |
| **Resultado esperado** | Cookie `ds_session` con flags HttpOnly y SameSite · No accesible desde JavaScript |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### SEC-03 — Aislamiento entre usuarios
| | |
|---|---|
| **Qué se prueba** | Un usuario no puede ver proyectos de otro |
| **Precondiciones** | Dos usuarios distintos con proyectos propios |
| **Pasos** | 1. Obtener project_id del usuario A · 2. Hacer GET como usuario B |
| **Resultado esperado** | HTTP 403 "Sin acceso" |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

### SEC-04 — CORS restrictivo
| | |
|---|---|
| **Qué se prueba** | El backend solo acepta peticiones del origen correcto |
| **Precondiciones** | Backend corriendo |
| **Pasos** | 1. Desde `http://evil.com` hacer fetch al backend |
| **Resultado esperado** | Error CORS · Sin datos expuestos |
| **Resultado obtenido** | |
| **Estado** | ⚠️ Pendiente |

---

## 20. Resumen de Estado

| Área | Tests | ✅ Pasa | ❌ Falla | ⚠️ Pendiente |
|------|-------|---------|---------|-------------|
| Autenticación | 10 | 0 | 0 | 10 |
| Dashboard | 4 | 0 | 0 | 4 |
| Proyectos | 5 | 0 | 0 | 5 |
| Wizard | 5 | 0 | 0 | 5 |
| Visor de Documento | 5 | 0 | 0 | 5 |
| Secciones y Comentarios | 8 | 0 | 0 | 8 |
| Aprobación y Rechazo | 5 | 0 | 0 | 5 |
| Regeneración | 5 | 0 | 0 | 5 |
| Historial de Versiones | 3 | 0 | 0 | 3 |
| Invitaciones | 6 | 0 | 0 | 6 |
| Notificaciones | 7 | 0 | 0 | 7 |
| Archivado | 5 | 0 | 0 | 5 |
| Facturación | 3 | 0 | 0 | 3 |
| Admin | 2 | 0 | 0 | 2 |
| Feature Gates | 3 | 0 | 0 | 3 |
| Componentes UI | 3 | 0 | 0 | 3 |
| Usabilidad y Responsive | 7 | 0 | 0 | 7 |
| Seguridad | 4 | 0 | 0 | 4 |
| **TOTAL** | **95** | **0** | **0** | **95** |

---

## Notas de ejecución

Al ejecutar cada test, rellenar "Resultado obtenido" y cambiar el estado:
- **✅ Pasa** — comportamiento exactamente el esperado
- **❌ Falla** — comportamiento diferente al esperado (añadir descripción del fallo)
- **🔄 Bloqueado** — no se puede ejecutar por dependencia o prerrequisito no cumplido

### Orden de ejecución recomendado
1. Prerrequisitos → Verificar infraestructura
2. AUTH-01 a AUTH-10 → Base de usuarios de prueba
3. PROJ-01 a PROJ-03 → Crear datos de prueba
4. WIZ-01 a WIZ-04 → Generar documento de prueba
5. DOC-01 a DOC-05 → Verificar generación
6. COM-01 a COM-08 → Secciones y comentarios
7. APR-01 a APR-05 → Aprobación/rechazo
8. REG-01 a REG-05 + VER-01 a VER-03 → Regeneración y versiones
9. INV-01 a INV-06 → Flujo de invitación
10. NOT-01 a NOT-07 → Notificaciones
11. ARCH-01 a ARCH-05 → Archivado
12. BIL, ADMIN, GATE, UI, UX, SEC → Tests restantes
