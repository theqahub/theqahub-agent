"""
Technical decision matrix for browser discovery engines.
"""

from __future__ import annotations

from agent.discovery.engines.engine_registry import list_registered_engines


ENGINE_MATRIX = [
    {
        "factor": "SPA moderna",
        "playwright": {
            "rating": "Muy bueno",
            "description": "Espera runtime JS con bastante estabilidad y ofrece buena observabilidad del render inicial.",
            "impact": "Reduce ruido operativo en apps React, Vue, Angular y microfrontends modernos.",
        },
        "puppeteer": {
            "rating": "Muy bueno",
            "description": "Excelente encaje cuando el landscape es Chromium-first y la app depende mucho de JS.",
            "impact": "Muy fuerte para SPAs modernas, con menos neutralidad multi-browser.",
        },
        "selenium": {
            "rating": "Adecuado",
            "description": "Puede explorar SPAs, pero suele requerir mas disciplina operativa y soporte adicional.",
            "impact": "Funciona, aunque no suele ser la opcion mas eficiente para discovery intensivo en JS.",
        },
        "raw_cdp": {
            "rating": "Excelente en casos expertos",
            "description": "Permite inspeccion extremadamente detallada del runtime Chromium.",
            "impact": "Muy potente si el equipo puede asumir complejidad alta.",
        },
    },
    {
        "factor": "Cross-browser",
        "playwright": {
            "rating": "Muy bueno",
            "description": "Provee una API consistente sobre Chromium, Firefox y WebKit.",
            "impact": "Facilita discovery comparable en varios browsers con menor friccion.",
        },
        "puppeteer": {
            "rating": "Limitado",
            "description": "Su fortaleza real sigue siendo Chromium.",
            "impact": "No es la mejor base si el producto necesita amplitud browser como requisito central.",
        },
        "selenium": {
            "rating": "Muy bueno",
            "description": "Su alcance historico y ecosistema lo hacen fuerte en escenarios cross-browser.",
            "impact": "Encaja bien en organizaciones donde browser parity pesa mucho.",
        },
        "raw_cdp": {
            "rating": "Reducido",
            "description": "CDP puro es esencialmente Chromium-centric.",
            "impact": "No conviene si se necesita exploracion amplia entre motores de navegador.",
        },
    },
    {
        "factor": "Captura de red",
        "playwright": {
            "rating": "Muy bueno",
            "description": "Permite observar requests, respuestas y actividad fetch/xhr con una API madura.",
            "impact": "Aporta discovery util sin introducir demasiada complejidad adicional.",
        },
        "puppeteer": {
            "rating": "Muy bueno",
            "description": "La observabilidad de red sobre Chromium es muy solida.",
            "impact": "Especialmente atractivo para apps modernas donde la red explica gran parte del comportamiento.",
        },
        "selenium": {
            "rating": "Adecuado con piezas extra",
            "description": "Puede cubrirlo, aunque a menudo con proxies, drivers extendidos o tooling complementario.",
            "impact": "Mayor friccion para obtener la misma profundidad de telemetria.",
        },
        "raw_cdp": {
            "rating": "Excelente",
            "description": "Permite control muy fino del plano de red a nivel de protocolo.",
            "impact": "Ideal cuando la telemetria de red es una prioridad de producto.",
        },
    },
    {
        "factor": "Storage/cookies",
        "playwright": {
            "rating": "Muy bueno",
            "description": "Expone cookies y storage con una interfaz muy directa.",
            "impact": "Permite inferir auth, persistencia y session bootstrap con poco esfuerzo.",
        },
        "puppeteer": {
            "rating": "Muy bueno",
            "description": "Buen acceso al estado del browser, especialmente en Chromium.",
            "impact": "Muy util en SPAs que guardan tokens o metadata en storage.",
        },
        "selenium": {
            "rating": "Adecuado",
            "description": "Cookies estan bien cubiertas; storage puede requerir mas JS auxiliar.",
            "impact": "Suficiente para discovery general, menos elegante para inspeccion profunda.",
        },
        "raw_cdp": {
            "rating": "Excelente",
            "description": "Acceso tecnico muy fino al estado del browser y su persistencia.",
            "impact": "Muy potente para diagnostico y producto de observabilidad avanzado.",
        },
    },
    {
        "factor": "Console/page errors",
        "playwright": {
            "rating": "Muy bueno",
            "description": "Captura bien errores de consola y runtime con un modelo consistente.",
            "impact": "Muy valioso para entender apps rotas o parcialmente renderizadas.",
        },
        "puppeteer": {
            "rating": "Muy bueno",
            "description": "Gran visibilidad en Chromium sobre errores runtime y telemetria de pagina.",
            "impact": "Fuerte para apps frontend complejas o con problemas intermitentes de render.",
        },
        "selenium": {
            "rating": "Adecuado",
            "description": "Puede cubrirlo, pero no siempre con la misma ergonomia o completitud nativa.",
            "impact": "Suficiente en enterprise, menos fino para observabilidad de producto.",
        },
        "raw_cdp": {
            "rating": "Excelente",
            "description": "Muy fuerte para recibir eventos detallados del runtime del browser.",
            "impact": "Ideal si el producto necesita mucha precision tecnica en runtime.",
        },
    },
    {
        "factor": "Apps legacy",
        "playwright": {
            "rating": "Bueno con limites contextuales",
            "description": "Puede explorar muchas apps legacy, aunque no siempre es el fit organizacional mas natural.",
            "impact": "Tecnicamente capaz, pero no siempre el camino con menos friccion corporativa.",
        },
        "puppeteer": {
            "rating": "Limitado",
            "description": "Encaja peor si el legacy no es Chromium-centric o depende de entornos muy tradicionales.",
            "impact": "No suele ser la primera recomendacion para paisajes heredados grandes.",
        },
        "selenium": {
            "rating": "Muy bueno",
            "description": "Su historia y ecosistema enterprise le dan ventaja clara en legado y grids existentes.",
            "impact": "Suele ser la apuesta mas realista para organizaciones tradicionales.",
        },
        "raw_cdp": {
            "rating": "Selectivo",
            "description": "Demasiado especializado para gran parte de los paisajes legacy generalistas.",
            "impact": "Solo tiene sentido en equipos expertos con necesidades muy concretas.",
        },
    },
    {
        "factor": "CI/CD cloud",
        "playwright": {
            "rating": "Muy bueno",
            "description": "Funciona bien en runners efimeros y pipelines modernos con browsers gestionados.",
            "impact": "Acelera adopcion en plataformas cloud-native.",
        },
        "puppeteer": {
            "rating": "Muy bueno",
            "description": "Muy comodo en pipelines Chromium-first y workflows centrados en Node/JS.",
            "impact": "Gran fit para stacks web modernos de baja friccion operativa.",
        },
        "selenium": {
            "rating": "Adecuado",
            "description": "Puede funcionar muy bien, pero a menudo con grids o piezas de infraestructura adicionales.",
            "impact": "Mas peso operativo comparado con motores mas modernos.",
        },
        "raw_cdp": {
            "rating": "Bueno para equipos expertos",
            "description": "Escala bien si el equipo domina el stack y acepta mayor complejidad.",
            "impact": "Poderoso, pero no es la opcion mas simple para la mayoria de equipos.",
        },
    },
    {
        "factor": "Enterprise tradicional",
        "playwright": {
            "rating": "Bueno",
            "description": "Cada vez encaja mejor, aunque depende de la madurez y gobernanza del equipo.",
            "impact": "Puede entrar bien en empresas modernas o en transformacion, no siempre en las mas conservadoras.",
        },
        "puppeteer": {
            "rating": "Variable",
            "description": "Su foco Chromium y ecosistema JS puede gustar menos en organizaciones muy estandarizadas.",
            "impact": "Puede verse como menos alineado con modelos corporativos tradicionales.",
        },
        "selenium": {
            "rating": "Muy bueno",
            "description": "Es la referencia habitual en muchos paisajes corporativos y centros de excelencia QA.",
            "impact": "Suele reducir resistencia organizacional y reusa experiencia interna existente.",
        },
        "raw_cdp": {
            "rating": "Selectivo",
            "description": "Es mas comun en plataformas expertas que en marcos enterprise generalistas.",
            "impact": "Gran poder tecnico, menor facilidad de adopcion corporativa amplia.",
        },
    },
    {
        "factor": "Complejidad mantenimiento",
        "playwright": {
            "rating": "Equilibrada",
            "description": "Ofrece buen balance entre potencia y coste de operacion.",
            "impact": "Buena opcion cuando discovery necesita escalar sin explotar el coste tecnico.",
        },
        "puppeteer": {
            "rating": "Moderada",
            "description": "Puede mantenerse bien si el dominio browser es principalmente Chromium.",
            "impact": "El coste crece cuando se necesita mas amplitud de browsers o abstracciones extra.",
        },
        "selenium": {
            "rating": "Mas pesada",
            "description": "La amplitud de compatibilidad suele venir con mas piezas operativas.",
            "impact": "Puede ser muy razonable en enterprise, aunque no suele ser la opcion mas ligera.",
        },
        "raw_cdp": {
            "rating": "Alta exigencia",
            "description": "Su poder tecnico se paga con complejidad y mantenimiento mas alto.",
            "impact": "Solo compensa si el producto realmente aprovecha ese nivel de control.",
        },
    },
    {
        "factor": "Control tecnico bajo nivel",
        "playwright": {
            "rating": "Bueno",
            "description": "Ofrece bastante control sin bajar al nivel mas crudo del protocolo.",
            "impact": "Muy util para la mayoria de necesidades de discovery sin excesiva complejidad.",
        },
        "puppeteer": {
            "rating": "Muy bueno",
            "description": "Tiene un encaje natural cuando se quiere acercarse mucho a Chromium/CDP.",
            "impact": "Buena opcion intermedia entre DX y control bajo nivel.",
        },
        "selenium": {
            "rating": "Limitado",
            "description": "Su fortaleza no es el control fino del runtime sino la compatibilidad amplia.",
            "impact": "Puede quedarse corto para discovery muy orientado a observabilidad profunda.",
        },
        "raw_cdp": {
            "rating": "Excelente",
            "description": "Es la opcion mas fuerte cuando el producto necesita control directo del protocolo.",
            "impact": "Maximo poder tecnico, con coste alto de especializacion.",
        },
    },
]


def get_engine_matrix() -> list[dict]:
    return ENGINE_MATRIX


def format_engine_matrix() -> str:
    engines = [engine["id"] for engine in list_registered_engines() if engine["id"] != "auto"]
    lines = ["Matriz técnica de discovery:"]
    for row in ENGINE_MATRIX:
        lines.append("")
        lines.append(f"- {row['factor']}")
        for engine in engines:
            cell = row[engine]
            lines.append(
                f"  {engine}: {cell['rating']} - {cell['description']} Impacto: {cell['impact']}"
            )
    return "\n".join(lines)
