# Ejemplos ficticios. Las tarifas y los plazos no se trasladan al cliente nuevo.
ESTIMATION_EXAMPLES = [
    {
        "meeting_summary": (
            "Un comercio necesita una web interna para gestionar productos, "
            "ajustar stock y exportar el inventario. Dos roles: encargado y operador."
        ),
        "estimation": """
## Estimación: Gestión de inventario
- Relevamiento y diseño: 12–16 h.
- CRUD de productos y movimientos de stock: 28–36 h.
- Autenticación y dos roles: 12–16 h.
- Exportación CSV: 6–8 h.
- Pruebas y puesta en marcha: 12–16 h.
**Total: 70–92 h.** A USD 25/h confirmados para el ejemplo: **USD 1.750–2.300**.
Supuesto: una sola sucursal. Fuera de alcance: integración con proveedores.
Pregunta: ¿el inventario inicial se carga manualmente o se importa?
""".strip(),
    },
    {
        "meeting_summary": (
            "Un centro necesita una agenda web con disponibilidad por profesional, "
            "reserva y cancelación de turnos, y confirmación por correo."
        ),
        "estimation": """
## Estimación: Agenda de turnos
- Definición de reglas y diseño: 10–14 h.
- Agenda, disponibilidad y reserva: 26–36 h.
- Panel de profesionales y cancelación: 16–22 h.
- Confirmación por correo: 6–10 h.
- Pruebas y puesta en marcha: 12–16 h.
**Total: 70–98 h.** A USD 30/h confirmados para el ejemplo: **USD 2.100–2.940**.
Supuesto: una sede. Fuera de alcance: pagos y sincronización con calendarios.
Pregunta: ¿hasta cuándo puede cancelar un paciente?
""".strip(),
    },
]
