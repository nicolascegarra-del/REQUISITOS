"""
Generación de PDF con WeasyPrint a partir del documento JSON generado por Claude.
"""
import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)

SECTION_TITLES = {
    "executive_summary": "Resumen Ejecutivo",
    "business_objective": "Objetivo de Negocio",
    "data_sources": "Fuentes de Datos",
    "data_specification": "Especificación de Datos",
    "business_rules": "Reglas de Negocio",
    "update_frequency_and_sla": "Frecuencia de Actualización y SLA",
    "risks_and_dependencies": "Riesgos y Dependencias",
    "acceptance_criteria": "Criterios de Aceptación",
    "next_steps": "Próximos Pasos",
}


def _render_value(value: Any) -> str:
    """Convierte un valor JSON a HTML legible."""
    if isinstance(value, list):
        items = "".join(f"<li>{_render_value(item)}</li>" for item in value)
        return f"<ul>{items}</ul>"
    if isinstance(value, dict):
        rows = "".join(
            f"<tr><td><strong>{k}</strong></td><td>{_render_value(v)}</td></tr>"
            for k, v in value.items()
        )
        return f"<table>{rows}</table>"
    return str(value)


def generate_document_pdf(
    project_name: str,
    version: int,
    doc_json: dict[str, Any],
    reference_images: list[dict[str, str]],
    approved_by: str | None = None,
    approved_at: datetime | None = None,
) -> bytes:
    """
    Genera un PDF a partir del documento JSON estructurado.
    Devuelve bytes del PDF.
    """
    from weasyprint import HTML

    sections_html = ""
    for key, title in SECTION_TITLES.items():
        content = doc_json.get(key)
        if content is None:
            continue
        sections_html += f"""
        <div class="section">
            <h2>{title}</h2>
            <div class="section-content">{_render_value(content)}</div>
        </div>
        """

    # Galería de imágenes de referencia
    images_html = ""
    if reference_images:
        img_items = "".join(
            f"""
            <div class="image-item">
                <img src="{img['url']}" alt="{img.get('caption', '')}">
                {f'<p class="caption">{img["caption"]}</p>' if img.get("caption") else ""}
            </div>
            """
            for img in reference_images
        )
        images_html = f"""
        <div class="section">
            <h2>Imágenes de Referencia Visual</h2>
            <div class="image-gallery">{img_items}</div>
        </div>
        """

    # Footer de aprobación
    if approved_by and approved_at:
        footer_text = f"Aprobado por {approved_by} el {approved_at.strftime('%d/%m/%Y %H:%M')} UTC"
    else:
        footer_text = "Pendiente de aprobación"

    date_str = datetime.utcnow().strftime("%d/%m/%Y")

    html_content = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <style>
            @page {{
                size: A4;
                margin: 2cm 2.5cm;
                @bottom-center {{
                    content: "{footer_text}";
                    font-size: 9px;
                    color: #6B7280;
                }}
                @bottom-right {{
                    content: "Página " counter(page) " de " counter(pages);
                    font-size: 9px;
                    color: #6B7280;
                }}
            }}

            body {{
                font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
                font-size: 11px;
                line-height: 1.6;
                color: #374151;
            }}

            .header {{
                display: flex;
                justify-content: space-between;
                align-items: flex-start;
                border-bottom: 3px solid #051937;
                padding-bottom: 16px;
                margin-bottom: 24px;
            }}

            .header-logo {{
                font-size: 22px;
                font-weight: bold;
                color: #051937;
            }}

            .header-info {{
                text-align: right;
                color: #6B7280;
                font-size: 10px;
            }}

            .header-info .project-name {{
                font-size: 14px;
                font-weight: bold;
                color: #374151;
            }}

            .section {{
                margin-bottom: 20px;
                page-break-inside: avoid;
            }}

            h2 {{
                font-size: 14px;
                font-weight: bold;
                color: #051937;
                border-left: 4px solid #2E6DB4;
                padding-left: 10px;
                margin-bottom: 8px;
            }}

            .section-content {{
                padding-left: 14px;
            }}

            ul {{
                margin: 4px 0;
                padding-left: 20px;
            }}

            li {{
                margin-bottom: 3px;
            }}

            table {{
                width: 100%;
                border-collapse: collapse;
                margin: 8px 0;
                font-size: 10px;
            }}

            td {{
                padding: 6px 8px;
                border: 1px solid #E5E7EB;
                vertical-align: top;
            }}

            tr:nth-child(even) td {{
                background-color: #F9FAFB;
            }}

            .image-gallery {{
                display: flex;
                flex-wrap: wrap;
                gap: 12px;
                margin-top: 8px;
            }}

            .image-item {{
                max-width: 45%;
            }}

            .image-item img {{
                width: 100%;
                border: 1px solid #E5E7EB;
                border-radius: 4px;
            }}

            .caption {{
                font-size: 9px;
                color: #6B7280;
                text-align: center;
                margin-top: 4px;
            }}
        </style>
    </head>
    <body>
        <div class="header">
            <div class="header-logo">DataScope</div>
            <div class="header-info">
                <div class="project-name">{project_name}</div>
                <div>Versión {version} · {date_str}</div>
                <div>Documento de Requisitos</div>
            </div>
        </div>

        {sections_html}
        {images_html}
    </body>
    </html>
    """

    pdf_bytes = HTML(string=html_content).write_pdf()
    logger.info("PDF generado para proyecto '%s' v%d — %d bytes", project_name, version, len(pdf_bytes))
    return pdf_bytes
