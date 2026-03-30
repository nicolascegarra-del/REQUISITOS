"""
Seed idempotente de WizardSteps para tipos dashboard y pipeline.
6 fases × 2 tipos = 12 registros.
"""
import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.document import WizardStep

logger = logging.getLogger(__name__)

WIZARD_STEPS = [
    # ── DASHBOARD ────────────────────────────────────────────────────────────
    {
        "project_type": "dashboard",
        "step_order": 1,
        "title": "Contexto del proyecto",
        "description": "Cuéntanos el contexto del negocio y el objetivo principal del dashboard.",
        "questions_json": [
            {
                "key": "company_context",
                "label": "¿A qué se dedica tu empresa o departamento?",
                "type": "textarea",
                "placeholder": "ej. Somos el equipo de ventas de una empresa de retail con 50 tiendas en España.",
                "required": True,
            },
            {
                "key": "project_objective",
                "label": "¿Cuál es el objetivo principal de este dashboard?",
                "type": "textarea",
                "placeholder": "ej. Necesitamos monitorizar las ventas diarias por tienda y comparar con el objetivo mensual.",
                "required": True,
            },
            {
                "key": "target_audience",
                "label": "¿Quién va a usar el dashboard?",
                "type": "select",
                "options": ["Dirección / C-Level", "Mandos intermedios", "Operaciones / Analistas", "Equipo mixto"],
                "required": True,
            },
            {
                "key": "decision_types",
                "label": "¿Qué tipo de decisiones se tomarán con este dashboard?",
                "type": "textarea",
                "placeholder": "ej. Decidir si abrir o cerrar tiendas, asignar presupuesto de marketing por zona.",
                "required": False,
            },
        ],
    },
    {
        "project_type": "dashboard",
        "step_order": 2,
        "title": "Fuentes de datos",
        "description": "¿De dónde vienen los datos que necesita el dashboard?",
        "questions_json": [
            {
                "key": "data_sources",
                "label": "¿Qué sistemas o bases de datos contienen los datos?",
                "type": "textarea",
                "placeholder": "ej. SAP ERP para ventas, MySQL con el CRM, archivos Excel de logística.",
                "required": True,
            },
            {
                "key": "data_owners",
                "label": "¿Quién es el responsable de cada fuente de datos?",
                "type": "textarea",
                "placeholder": "ej. IT gestiona SAP, el equipo comercial mantiene el Excel.",
                "required": False,
            },
            {
                "key": "data_availability",
                "label": "¿Los datos ya están disponibles o hay que construir la integración?",
                "type": "select",
                "options": [
                    "Ya disponibles y accesibles",
                    "Disponibles pero necesitan integración",
                    "Hay que construir la extracción desde cero",
                    "Mixto (algunas fuentes disponibles, otras no)",
                ],
                "required": True,
            },
            {
                "key": "historical_data",
                "label": "¿Cuánto histórico de datos existe y cuánto necesitas?",
                "type": "textarea",
                "placeholder": "ej. Tenemos 3 años de historial en SAP, necesitamos al menos 2 años para tendencias.",
                "required": False,
            },
        ],
    },
    {
        "project_type": "dashboard",
        "step_order": 3,
        "title": "KPIs y métricas",
        "description": "Define qué quieres medir y cómo.",
        "questions_json": [
            {
                "key": "main_kpis",
                "label": "Lista los KPIs principales que debe mostrar el dashboard",
                "type": "textarea",
                "placeholder": "ej. Ventas totales, Ticket medio, Tasa de conversión, Variación vs mes anterior.",
                "required": True,
            },
            {
                "key": "kpi_formulas",
                "label": "¿Hay algún KPI con cálculo especial o definición propia?",
                "type": "textarea",
                "placeholder": "ej. 'Ticket medio' = Ventas netas / Número de transacciones (excluir devoluciones).",
                "required": False,
            },
            {
                "key": "dimensions",
                "label": "¿Por qué dimensiones necesitas analizar los datos?",
                "type": "multiselect",
                "options": ["Fecha / Período", "Tienda / Sucursal", "Producto / Categoría", "Región / País", "Canal (online/offline)", "Comercial / Representante", "Cliente / Segmento", "Otro"],
                "required": True,
            },
            {
                "key": "targets",
                "label": "¿Existen objetivos o presupuestos contra los que comparar?",
                "type": "textarea",
                "placeholder": "ej. Sí, tenemos presupuesto mensual por tienda en Excel. Queremos ver % de cumplimiento.",
                "required": False,
            },
        ],
    },
    {
        "project_type": "dashboard",
        "step_order": 4,
        "title": "Reglas de negocio",
        "description": "Define las reglas que afectan al cálculo y visualización de los datos.",
        "questions_json": [
            {
                "key": "business_rules",
                "label": "¿Hay reglas de negocio que afecten a los cálculos?",
                "type": "textarea",
                "placeholder": "ej. Excluir tiendas cerradas, no contar devoluciones de más de 90 días, agrupar regiones según mapa comercial propio.",
                "required": True,
            },
            {
                "key": "data_quality_issues",
                "label": "¿Hay problemas conocidos de calidad de datos?",
                "type": "textarea",
                "placeholder": "ej. Los códigos de tienda cambiaron en 2022, hay registros duplicados en el CRM.",
                "required": False,
            },
            {
                "key": "access_restrictions",
                "label": "¿Hay restricciones de acceso? ¿Cada usuario ve solo sus datos?",
                "type": "textarea",
                "placeholder": "ej. Los directores regionales solo deben ver sus tiendas.",
                "required": False,
            },
            {
                "key": "special_calculations",
                "label": "¿Hay cálculos especiales como YTD, MTD, variaciones o rankings?",
                "type": "multiselect",
                "options": ["YTD (año hasta la fecha)", "MTD (mes hasta la fecha)", "Variación vs período anterior", "Variación vs año anterior", "Rankings / Top N", "Acumulados", "Ninguno"],
                "required": False,
            },
        ],
    },
    {
        "project_type": "dashboard",
        "step_order": 5,
        "title": "Requisitos técnicos",
        "description": "Frecuencia de actualización, SLA y aspectos técnicos.",
        "questions_json": [
            {
                "key": "update_frequency",
                "label": "¿Con qué frecuencia deben actualizarse los datos?",
                "type": "select",
                "options": ["Tiempo real (streaming)", "Cada hora", "Diario (mañana)", "Diario (noche)", "Semanal", "Mensual"],
                "required": True,
            },
            {
                "key": "sla",
                "label": "¿Cuál es el SLA máximo de latencia aceptable?",
                "type": "textarea",
                "placeholder": "ej. Los datos de ventas deben estar disponibles antes de las 9:00 del día siguiente.",
                "required": False,
            },
            {
                "key": "platform",
                "label": "¿En qué herramienta se visualizará el dashboard?",
                "type": "select",
                "options": ["Power BI", "Tableau", "Looker / Looker Studio", "Metabase", "Grafana", "Custom / Web", "Por definir"],
                "required": True,
            },
            {
                "key": "volume_estimate",
                "label": "¿Cuántos registros/filas aproximados tienen las tablas principales?",
                "type": "textarea",
                "placeholder": "ej. Tabla de ventas: ~5M registros/año, tabla de clientes: ~200K.",
                "required": False,
            },
        ],
    },
    {
        "project_type": "dashboard",
        "step_order": 6,
        "title": "Referencia visual e información adicional",
        "description": "Sube imágenes de referencia y añade cualquier información que no hayamos cubierto.",
        "questions_json": [
            {
                "key": "reference_images",
                "label": "Sube imágenes de dashboards de referencia o mockups",
                "type": "image_upload",
                "max_files": 5,
                "accepted_types": ["image/png", "image/jpeg", "image/webp"],
                "required": False,
                "hint": "Puedes subir capturas de otros dashboards, bocetos o referencias visuales que quieras que tengamos en cuenta.",
            },
            {
                "key": "additional_notes",
                "label": "¿Hay algo más que debamos saber sobre este proyecto?",
                "type": "textarea",
                "placeholder": "ej. Hay una auditoría en Q1, el proyecto debe estar listo antes de febrero.",
                "required": False,
            },
            {
                "key": "urgency",
                "label": "¿Cuál es la prioridad y urgencia del proyecto?",
                "type": "select",
                "options": ["Alta — necesario en menos de 1 mes", "Media — en 1-3 meses", "Baja — en más de 3 meses", "Sin fecha definida"],
                "required": False,
            },
        ],
    },

    # ── PIPELINE ─────────────────────────────────────────────────────────────
    {
        "project_type": "pipeline",
        "step_order": 1,
        "title": "Contexto del pipeline",
        "description": "Cuéntanos el objetivo y el contexto de este pipeline de datos.",
        "questions_json": [
            {
                "key": "company_context",
                "label": "¿A qué se dedica tu empresa o departamento?",
                "type": "textarea",
                "placeholder": "ej. Somos el equipo de datos de una empresa de e-commerce.",
                "required": True,
            },
            {
                "key": "pipeline_objective",
                "label": "¿Cuál es el objetivo de este pipeline?",
                "type": "textarea",
                "placeholder": "ej. Integrar datos de ventas de Shopify con nuestro warehouse en BigQuery para análisis de retención.",
                "required": True,
            },
            {
                "key": "pipeline_type",
                "label": "¿Qué tipo de pipeline es?",
                "type": "select",
                "options": ["ETL (Extract → Transform → Load)", "ELT (Extract → Load → Transform)", "Streaming / Tiempo real", "Batch (por lotes)", "API → Warehouse", "Mixto"],
                "required": True,
            },
            {
                "key": "consumers",
                "label": "¿Quién o qué va a consumir los datos procesados?",
                "type": "textarea",
                "placeholder": "ej. Dashboard en Power BI, modelo ML de churn, equipo de analistas en SQL.",
                "required": True,
            },
        ],
    },
    {
        "project_type": "pipeline",
        "step_order": 2,
        "title": "Fuentes de datos",
        "description": "Define los sistemas de origen y las tablas o endpoints que necesita el pipeline.",
        "questions_json": [
            {
                "key": "source_systems",
                "label": "¿De qué sistemas se extraen los datos?",
                "type": "textarea",
                "placeholder": "ej. Shopify (API REST), PostgreSQL del ERP, archivos CSV en S3.",
                "required": True,
            },
            {
                "key": "source_tables",
                "label": "¿Qué tablas o endpoints específicos necesitas?",
                "type": "textarea",
                "placeholder": "ej. orders, order_items, customers de Shopify. Tabla 'facturas' del ERP.",
                "required": True,
            },
            {
                "key": "source_volume",
                "label": "¿Qué volumen de datos manejan las fuentes?",
                "type": "textarea",
                "placeholder": "ej. ~10K pedidos/día, 5M de filas históricas en el ERP.",
                "required": False,
            },
            {
                "key": "source_access",
                "label": "¿Tienes acceso a las fuentes o hay restricciones?",
                "type": "textarea",
                "placeholder": "ej. Acceso a API con rate limit de 1000 req/min. ERP solo accesible desde VPN.",
                "required": False,
            },
        ],
    },
    {
        "project_type": "pipeline",
        "step_order": 3,
        "title": "Transformaciones y reglas",
        "description": "¿Qué transformaciones deben aplicarse a los datos?",
        "questions_json": [
            {
                "key": "transformations",
                "label": "¿Qué transformaciones principales necesita el pipeline?",
                "type": "multiselect",
                "options": [
                    "Limpieza y normalización",
                    "Enriquecimiento (joins con otras tablas)",
                    "Agregaciones (sumas, medias, conteos)",
                    "Deduplicación",
                    "Cambios de formato (fechas, monedas)",
                    "Cálculo de métricas derivadas",
                    "Filtrado / Masking de datos sensibles",
                    "Otra",
                ],
                "required": True,
            },
            {
                "key": "business_rules",
                "label": "¿Hay reglas de negocio específicas a aplicar?",
                "type": "textarea",
                "placeholder": "ej. Excluir pedidos cancelados antes de 24h, convertir precios a EUR, cruzar con tabla de segmentos.",
                "required": True,
            },
            {
                "key": "data_quality",
                "label": "¿Qué validaciones de calidad deben aplicarse?",
                "type": "textarea",
                "placeholder": "ej. El email no puede ser nulo, los importes deben ser > 0, las fechas en ISO 8601.",
                "required": False,
            },
            {
                "key": "error_handling",
                "label": "¿Qué debe pasar cuando hay datos erróneos?",
                "type": "select",
                "options": [
                    "Rechazar registro y loguear",
                    "Aplicar valor por defecto y continuar",
                    "Parar el pipeline y alertar",
                    "Quarantine: mover a tabla de errores para revisión",
                ],
                "required": True,
            },
        ],
    },
    {
        "project_type": "pipeline",
        "step_order": 4,
        "title": "Destino de los datos",
        "description": "¿Dónde y cómo se almacenan los datos procesados?",
        "questions_json": [
            {
                "key": "destination",
                "label": "¿Dónde se cargan los datos procesados?",
                "type": "textarea",
                "placeholder": "ej. BigQuery dataset 'analytics', tabla 'dim_orders'. También a S3 en Parquet.",
                "required": True,
            },
            {
                "key": "load_strategy",
                "label": "¿Qué estrategia de carga se usará?",
                "type": "select",
                "options": [
                    "Full Refresh (reemplazar todo)",
                    "Incremental (solo datos nuevos/modificados)",
                    "Upsert (insertar o actualizar)",
                    "Append (solo añadir, nunca actualizar)",
                ],
                "required": True,
            },
            {
                "key": "output_format",
                "label": "¿En qué formato deben estar los datos de salida?",
                "type": "textarea",
                "placeholder": "ej. Tablas SQL normalizadas en 3NF, o tablas desnormalizadas para consumo directo.",
                "required": False,
            },
            {
                "key": "retention",
                "label": "¿Cuánto tiempo deben conservarse los datos?",
                "type": "select",
                "options": ["30 días", "90 días", "1 año", "3 años", "Indefinido", "Por definir"],
                "required": False,
            },
        ],
    },
    {
        "project_type": "pipeline",
        "step_order": 5,
        "title": "Frecuencia, SLA y alertas",
        "description": "Aspectos técnicos de operación del pipeline.",
        "questions_json": [
            {
                "key": "schedule",
                "label": "¿Con qué frecuencia debe ejecutarse el pipeline?",
                "type": "select",
                "options": ["Tiempo real (streaming)", "Cada 15 minutos", "Cada hora", "Diario (madrugada)", "Diario (bajo demanda)", "Semanal", "Mensual"],
                "required": True,
            },
            {
                "key": "sla",
                "label": "¿Cuál es el SLA de disponibilidad de los datos?",
                "type": "textarea",
                "placeholder": "ej. Los datos deben estar disponibles antes de las 7:00 cada mañana.",
                "required": False,
            },
            {
                "key": "alerting",
                "label": "¿Quién debe recibir alertas si el pipeline falla?",
                "type": "textarea",
                "placeholder": "ej. El equipo de datos vía Slack, y el CTO por email si el fallo dura más de 1h.",
                "required": False,
            },
            {
                "key": "orchestrator",
                "label": "¿Qué orquestador o scheduler se usará?",
                "type": "select",
                "options": ["Apache Airflow", "Prefect", "Dagster", "dbt Cloud", "Azure Data Factory", "AWS Glue", "Celery / Cron", "Por definir"],
                "required": False,
            },
        ],
    },
    {
        "project_type": "pipeline",
        "step_order": 6,
        "title": "Referencia visual e información adicional",
        "description": "Sube diagramas de arquitectura o referencias y añade cualquier información adicional.",
        "questions_json": [
            {
                "key": "reference_images",
                "label": "Sube diagramas de arquitectura, flujos de datos o referencias",
                "type": "image_upload",
                "max_files": 5,
                "accepted_types": ["image/png", "image/jpeg", "image/webp"],
                "required": False,
                "hint": "Puedes subir diagramas de arquitectura actuales, flujos de datos esperados o cualquier referencia visual.",
            },
            {
                "key": "existing_pipeline",
                "label": "¿Existe ya algún pipeline o proceso manual que este sustituye?",
                "type": "textarea",
                "placeholder": "ej. Actualmente hay un script Python manual que se ejecuta los lunes. Queremos automatizarlo.",
                "required": False,
            },
            {
                "key": "additional_notes",
                "label": "¿Hay algo más que debamos saber?",
                "type": "textarea",
                "placeholder": "ej. Hay compliance GDPR, algunos campos son PII y deben enmascararse.",
                "required": False,
            },
        ],
    },
]


async def seed_wizard_steps(db: AsyncSession) -> None:
    """Siembra los pasos del wizard. Idempotente por (project_type, step_order)."""
    for step_data in WIZARD_STEPS:
        result = await db.execute(
            select(WizardStep).where(
                WizardStep.project_type == step_data["project_type"],
                WizardStep.step_order == step_data["step_order"],
            )
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            db.add(WizardStep(**step_data))
            logger.info(
                "WizardStep creado: %s fase %d",
                step_data["project_type"], step_data["step_order"]
            )
        else:
            logger.debug(
                "WizardStep ya existe: %s fase %d — omitido",
                step_data["project_type"], step_data["step_order"]
            )
    await db.flush()
