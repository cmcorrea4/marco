import streamlit as st
import requests
import json
from openai import OpenAI
import pandas as pd
from datetime import datetime, timezone, timedelta
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

COLOMBIA_TZ = timezone(timedelta(hours=-5))

def obtener_hora_colombia():
    return datetime.now(COLOMBIA_TZ)

st.set_page_config(
    page_title="Estaciones CORNARE",
    page_icon="🌿",
    layout="wide"
)

# ── Estilos ──────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* Sidebar compacta */
    [data-testid="stSidebar"] { min-width: 280px; max-width: 320px; }

    /* Tarjeta de sensor */
    .sensor-card {
        background: #f8fffe;
        border: 1px solid #d0eee8;
        border-left: 4px solid #2da58e;
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 8px;
    }
    .sensor-card .param { font-weight: 600; font-size: 0.9rem; color: #1a5c4f; }
    .sensor-card .valor { font-size: 1.4rem; font-weight: 700; color: #111; }
    .sensor-card .cat   { font-size: 0.78rem; color: #555; margin-top: 2px; }

    /* Badge categoría */
    .badge-buena    { background:#d4edda; color:#155724; padding:2px 8px; border-radius:12px; font-size:0.75rem; }
    .badge-moderada { background:#fff3cd; color:#856404; padding:2px 8px; border-radius:12px; font-size:0.75rem; }
    .badge-mala     { background:#f8d7da; color:#721c24; padding:2px 8px; border-radius:12px; font-size:0.75rem; }
    .badge-default  { background:#e2e3e5; color:#383d41; padding:2px 8px; border-radius:12px; font-size:0.75rem; }

    /* Respuesta IA */
    .ai-response {
        background: linear-gradient(135deg, #f0f9ff 0%, #e8f5e9 100%);
        border: 1px solid #b2dfdb;
        border-radius: 10px;
        padding: 16px 20px;
        margin-top: 10px;
        line-height: 1.7;
    }

    /* Título compacto */
    h1 { font-size: 1.6rem !important; margin-bottom: 0 !important; }
    .subheader-ts { font-size: 0.82rem; color: #666; margin-bottom: 16px; }

    /* Separador sutil */
    hr { border: none; border-top: 1px solid #eee; margin: 12px 0; }
</style>
""", unsafe_allow_html=True)

# ── Constantes ────────────────────────────────────────────────────────────────
API_BASE_URL = "https://marco.cornare.gov.co/api/v1/estaciones"

estaciones_por_region = {
    "Valle de San Nicolás": [
        "27 - San Vicente Ferrer","201 - Rionegro","33 - El Retiro","25 - El Retiro",
        "15 - El Retiro","204 - Rionegro","22 - Nariño","21 - Marinilla","20 - La Unión",
        "19 - La Ceja","17 - Granada","16 - El Santuario","13 - Cocorná","10 - San Francisco",
        "7 - El Carmen de Viboral","203 - Rionegro Centro","205 - La Ceja Centro",
        "206 - Marinilla Centro","207 - El Retiro Centro","208 - Granada Centro",
    ],
    "Porce Nus": [
        "30 - Santo Domingo","38 - San Roque","29 - San Roque","31 - Santo Domingo Norte",
        "32 - Santo Domingo Sur","34 - San Roque Centro","35 - Barbosa","36 - Girardota",
        "37 - Copacabana","39 - Yolombó","40 - Remedios","41 - Segovia",
    ],
    "Aguas": [
        "28 - San Carlos","18 - Guatapé","14 - Concepción","12 - Alejandría","11 - Abejorral",
        "9 - San Rafael","8 - Argelia","6 - Sonsón","5 - San Luis","42 - Peñol",
        "43 - San Carlos Norte","44 - Guatapé Centro","45 - San Rafael Centro",
        "46 - Alejandría Centro","47 - Concepción Centro","48 - Sonsón Centro",
    ],
    "Bosques": [
        "26 - Puerto Triunfo","24 - Puerto Nare","49 - Caracolí","50 - Maceo",
        "51 - Puerto Triunfo Norte","52 - Puerto Nare Centro","53 - San Luis Bosques","54 - La Dorada",
    ],
    "Magdalena Medio": [
        "23 - Puerto Berrío","55 - Puerto Berrío Centro","56 - Puerto Berrío Norte",
        "57 - Yondó","58 - Cantagallo","59 - Puerto Wilches","60 - Barrancabermeja",
    ],
    "Norte": ["61 - San Vicente Norte","62 - Cisneros","63 - Yalí"],
}

# Lista plana con región embebida para el selectbox
estaciones_flat = []
for region, lista in estaciones_por_region.items():
    for e in lista:
        estaciones_flat.append(f"{e} ({region})")

indice_default = next(
    (i for i, e in enumerate(estaciones_flat) if e.startswith("204 -")), 0
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🌿 CORNARE")
    st.markdown("Red de Monitoreo Ambiental")
    st.markdown("---")

    # Credenciales
    try:
        api_key = st.secrets["settings"]["key"]
        ia_disponible = True
        st.success("🔑 Credenciales OK")
    except Exception:
        api_key = None
        ia_disponible = False
        st.error("❌ Credenciales no configuradas")

    st.markdown("---")
    st.subheader("📍 Estación")

    estacion_sel = st.selectbox(
        "Selecciona una estación:",
        estaciones_flat,
        index=indice_default,
        label_visibility="collapsed",
    )
    estacion_codigo = estacion_sel.split(" - ")[0]

    obtener = st.button("🔄 Obtener datos", type="primary", use_container_width=True)

    # Info extra de la estación cargada
    if "datos_estacion" in st.session_state:
        datos = st.session_state["datos_estacion"]
        st.markdown("---")
        st.markdown("**Información de la estación**")
        st.markdown(f"- **ID API:** {datos.get('id','N/A')}")
        st.markdown(f"- **Código:** {datos.get('codigo','N/A')}")
        st.markdown(f"- **Ubicación:** {datos.get('ubicacion_campo','N/A')}")
        st.markdown(f"- **Red:** {datos.get('red','N/A')}")
        st.markdown(f"- **Clasificación:** {datos.get('clasificacion','N/A')}")
        lat = datos.get("latitud","")
        lon = datos.get("longitud","")
        if lat and lon:
            st.markdown(f"- **Coordenadas:** {lat}, {lon}")
        ts = st.session_state.get("timestamp_consulta")
        if ts:
            st.markdown(f"- **Consultado:** {ts.strftime('%Y-%m-%d %H:%M')} COT")

# ── Obtener datos ─────────────────────────────────────────────────────────────
def obtener_datos_estacion(codigo):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
        }
        r = requests.get(
            f"{API_BASE_URL}/{codigo}", headers=headers, timeout=20, verify=False
        )
        if r.status_code == 200:
            return r.json(), None
        return None, f"Error HTTP {r.status_code}"
    except Exception as e:
        return None, str(e)

if obtener:
    with st.spinner("Consultando API CORNARE…"):
        ts = obtener_hora_colombia()
        datos, error = obtener_datos_estacion(estacion_codigo)
    if datos:
        st.session_state["datos_estacion"] = datos
        st.session_state["estacion_codigo"] = estacion_codigo
        st.session_state["timestamp_consulta"] = ts
        st.session_state.pop("ai_respuesta", None)
    else:
        st.error(f"❌ {error}")

# ── Vista principal ───────────────────────────────────────────────────────────
if "datos_estacion" not in st.session_state:
    # Pantalla de bienvenida
    st.title("🌿 Consulta de Estaciones Meteorológicas CORNARE")
    st.markdown("Selecciona una estación en la barra lateral y haz clic en **Obtener datos**.")
    st.markdown("---")

    col1, col2, col3 = st.columns(3)
    total = sum(len(v) for v in estaciones_por_region.values())
    col1.metric("Estaciones", total)
    col2.metric("Regiones", len(estaciones_por_region))
    municipios = {e.split(" - ")[1].split(" (")[0] for v in estaciones_por_region.values() for e in v}
    col3.metric("Municipios", len(municipios))

    st.markdown("### Distribución por región")
    df_reg = pd.DataFrame(
        [{"Región": r, "Estaciones": len(l)} for r, l in estaciones_por_region.items()]
    )
    st.bar_chart(df_reg.set_index("Región"))

else:
    datos = st.session_state["datos_estacion"]
    ts    = st.session_state.get("timestamp_consulta", obtener_hora_colombia())

    # Encabezado limpio
    codigo_label = datos.get("label") or f"Estación {datos.get('codigo','')}"
    st.title(f"🌿 {codigo_label}")
    st.markdown(
        f'<p class="subheader-ts">Datos consultados el {ts.strftime("%d/%m/%Y a las %H:%M:%S")} (COT)</p>',
        unsafe_allow_html=True,
    )

    # ── Layout: mapa | sensores | IA ─────────────────────────────────────────
    col_mapa, col_sensores, col_ia = st.columns([1, 1.4, 1.6])

    # — Mapa —
    with col_mapa:
        st.markdown("#### 🗺️ Ubicación")
        lat = datos.get("latitud")
        lon = datos.get("longitud")
        if lat and lon:
            try:
                map_df = pd.DataFrame({"lat": [float(lat)], "lon": [float(lon)]})
                st.map(map_df, zoom=11)
            except Exception:
                st.info("Coordenadas no válidas")
        else:
            st.info("Sin coordenadas disponibles")

    # — Sensores —
    with col_sensores:
        st.markdown("#### 📊 Mediciones actuales")

        sensores = datos.get("sensores", {})
        if isinstance(sensores, dict) and sensores:
            def badge(cat):
                c = (cat or "").lower()
                if any(x in c for x in ["buena", "seguro", "moderada"]):
                    cls = "badge-buena" if "buena" in c or "seguro" in c else "badge-moderada"
                elif any(x in c for x in ["mala", "dañina", "peligrosa", "naranja"]):
                    cls = "badge-mala"
                else:
                    cls = "badge-default"
                return f'<span class="{cls}">{cat or "—"}</span>'

            for stype, sinfo in sensores.items():
                if not isinstance(sinfo, dict):
                    continue
                nombre = sinfo.get("parametro_nombre_corto", stype)
                valor  = sinfo.get("valor", "—")
                cat    = sinfo.get("categoria_value", "")
                st.markdown(
                    f"""<div class="sensor-card">
                        <div class="param">{nombre}</div>
                        <div class="valor">{valor}</div>
                        <div class="cat">{badge(cat)}</div>
                    </div>""",
                    unsafe_allow_html=True,
                )
        else:
            st.info("Sin datos de sensores")

    # — Análisis IA —
    with col_ia:
        st.markdown("#### 🤖 Análisis inteligente")

        if not ia_disponible:
            st.warning("Credenciales no configuradas. El análisis IA no está disponible.")
        else:
            def formatear_contexto(d):
                ctx = (
                    f"Estación: {d.get('label','N/A')}\n"
                    f"Ubicación: {d.get('ubicacion_campo','N/A')}\n"
                    f"Región: {d.get('region','N/A')}\n"
                    f"Coordenadas: {d.get('latitud','N/A')}, {d.get('longitud','N/A')}\n\n"
                    "SENSORES:\n"
                )
                for st_key, si in (d.get("sensores") or {}).items():
                    if isinstance(si, dict):
                        ctx += (
                            f"- {si.get('parametro_nombre_corto', st_key)}: "
                            f"{si.get('valor','N/A')} | "
                            f"Categoría: {si.get('categoria_value','N/A')}\n"
                        )
                return ctx

            def llamar_openai(pregunta, contexto):
                try:
                    client = OpenAI(api_key=api_key)
                    resp = client.chat.completions.create(
                        model="gpt-3.5-turbo",
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "Eres un especialista en monitoreo ambiental de CORNARE. "
                                    "Responde de forma clara y técnica basándote solo en los datos proporcionados.\n\n"
                                    + contexto
                                ),
                            },
                            {"role": "user", "content": pregunta},
                        ],
                        max_tokens=700,
                        temperature=0.3,
                    )
                    return resp.choices[0].message.content, None
                except Exception as e:
                    return None, str(e)

            # Campo de pregunta (sin placeholder con ejemplos)
            pregunta_input = st.text_area(
                "Escribe tu pregunta:",
                key="pregunta_texto",
                height=80,
                placeholder="¿Cómo está la calidad del aire?",
            )

            if st.button("🚀 Analizar", type="primary", use_container_width=True):
                if pregunta_input.strip():
                    with st.spinner("Analizando…"):
                        ctx = formatear_contexto(datos)
                        ans, err = llamar_openai(pregunta_input.strip(), ctx)
                    if ans:
                        st.session_state["ai_respuesta"] = ans
                    else:
                        st.error(f"❌ {err}")

            # Preguntas sugeridas (5 compactas)
            sugeridas = [
                "¿Cuál es el estado general de la calidad del aire?",
                "¿Algún parámetro supera los límites normales?",
                "¿Cuáles son los valores de PM2.5 y PM10?",
                "¿Cómo están las condiciones meteorológicas?",
                "Resume el estado ambiental de la zona",
            ]
            st.markdown("**Preguntas rápidas:**")
            for q in sugeridas:
                if st.button(q, key=f"sug_{q}", use_container_width=True):
                    with st.spinner("Analizando…"):
                        ctx = formatear_contexto(datos)
                        ans, err = llamar_openai(q, ctx)
                    if ans:
                        st.session_state["ai_respuesta"] = ans
                    else:
                        st.error(f"❌ {err}")

            # Mostrar respuesta IA
            if "ai_respuesta" in st.session_state:
                st.markdown(
                    f'<div class="ai-response">{st.session_state["ai_respuesta"]}</div>',
                    unsafe_allow_html=True,
                )

    # JSON raw (colapsado)
    with st.expander("🔍 JSON completo"):
        st.json(datos)

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    "<small>🌱 **CORNARE** · Red de monitoreo ambiental · Antioquia Oriental</small>",
    unsafe_allow_html=True,
)
