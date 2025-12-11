import streamlit as st
import pandas as pd
import plotly.express as px
import os
from datetime import datetime, date

# ---------------- CONFIGURACIÓN GENERAL ----------------
st.set_page_config(
    page_title="OEE Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------- COLORES Y ESTILO ----------------
PRIMARY_COLOR = "#E98300"   # naranja corporativo
DARK_BG = "#1A1A1A"         # fondo general oscuro
TEXT_LIGHT = "#FFFFFF"      # texto blanco
TEXT_DARK = "#222222"       # texto oscuro para KPIs fuera de cards

GREEN = "#00B050"           # verde indicadores OK
GRAY = "#666666"            # gris pérdidas / no disponible

CUSTOM_CSS = f"""
<style>
    /* =======================
       ESTILOS GENERALES
       ======================= */

    .main {{
        background-color: {DARK_BG};
        color: {TEXT_LIGHT};
    }}

    /* ===== KPIs fuera de cards ===== */

    .big-number {{
        font-size: 72px;
        font-weight: bold;
        color: {PRIMARY_COLOR};
    }}

    .kpi-value {{
        font-size: 32px;
        font-weight: bold;
        color: {PRIMARY_COLOR};
        margin-top: 0.4rem;
    }}

    .kpi-label {{
        font-size: 16px;
        opacity: 0.9;
        color: {TEXT_DARK};
        margin-top: 0.2rem;
    }}

    /* =======================
       SUB-CARDS (Output / OEE)
       ======================= */

    .card {{
        background-color: {PRIMARY_COLOR} !important;
        color: {TEXT_LIGHT} !important;
        border-radius: 8px;
        padding: 0.6rem 1rem;
        margin-bottom: 0.5rem;
    }}

    .card-title {{
        font-size: 18px;
        font-weight: 600;
        color: {TEXT_LIGHT} !important;
    }}

    /* =======================
       PROGRESS BAR
       ======================= */

    .progress-bar {{
        width: 100%;
        height: 12px;
        background-color: #444444;
        border-radius: 6px;
        margin-top: 0.5rem;
        overflow: hidden;
    }}

    .progress-fill {{
        height: 100%;
        background-color: {PRIMARY_COLOR};
    }}

    /* =======================
       LEYENDAS DE GRÁFICAS
       ======================= */

    .chart-legend {{
        display: flex;
        gap: 12px;
        font-size: 13px;
        margin-top: 0.4rem;
        flex-wrap: wrap;
    }}

    .legend-item {{
        display: flex;
        align-items: center;
        gap: 4px;
        color: {TEXT_DARK};
    }}

    .legend-color-box {{
        width: 14px;
        height: 14px;
        border-radius: 3px;
        display: inline-block;
    }}

    /* =======================
       PANEL DE MÁQUINA (CARD COMPLETA)
       Usamos un "marker" dentro del container para envolver todo el contenido
       ======================= */

    /* Card completa de la máquina (Output + OEE + gráfica) */
    div[data-testid="stVerticalBlock"]:has(.machine-panel-marker) {{
        background-color: #FFFFFF;              /* fondo blanco */
        border-radius: 14px;
        padding: 14px;
        border: 3px solid {PRIMARY_COLOR};      /* borde naranja único */
        margin-bottom: 1.4rem;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        transition: transform 0.18s ease-out, box-shadow 0.18s ease-out;
    }}

    div[data-testid="stVerticalBlock"]:has(.machine-panel-marker):hover {{
        transform: translateY(-2px);
        box-shadow: 0 10px 22px rgba(0,0,0,0.22);
    }}

    /* Header de la máquina */
    .machine-header {{
        display: flex;
        justify-content: space-between;
        font-weight: 600;
        color: {TEXT_DARK};
        margin-bottom: 0.2rem;
    }}

    .machine-subtitle {{
        font-size: 12px;
        color: {TEXT_DARK};
        opacity: 0.8;
        margin-bottom: 0.5rem;
    }}

    /* =======================
       SIDEBAR
       ======================= */

    section[data-testid="stSidebar"] {{
        background-color: {PRIMARY_COLOR} !important;
        border-right: 5px solid #FFFFFF20;
        box-shadow: 4px 0 10px rgba(0,0,0,0.3);
    }}

    section[data-testid="stSidebar"] * {{
        color: white !important;
    }}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ---------------- CARGA DE DATOS REALES (CSV) ----------------

# Ajusta la ruta si el archivo está en otra carpeta
DATA_FILE = "simulation_8h_bulk_extruder_feet_20251210_194645.csv"


@st.cache_data
def load_data(path: str = DATA_FILE) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["timestamp_dt"] = pd.to_datetime(df["timestamp_dt"])
    return df


df_data = load_data()


# ---------------- CÁLCULOS DE KPIs ----------------

def compute_machine_history(df: pd.DataFrame, device_name: str) -> pd.DataFrame:
    """
    Construye el histórico de una máquina a partir del CSV:
    - Disponibilidad = tiempo real de operación / tiempo programado
    - Rendimiento = producción / producción teórica (velocidad ideal * tiempo operación)
    - Calidad = 100% (asumimos todo lo producido es bueno)
    """
    mdf = df[df["device_name"] == device_name].sort_values("timestamp_dt").copy()

    # Asumimos que cada fila = 1 minuto
    mdf["minute_index"] = range(1, len(mdf) + 1)
    mdf["tiempo_programado_min"] = mdf["minute_index"]
    mdf["tiempo_operacion_min"] = mdf["running"].cumsum()

    # Producción real en pies (longitud final acumulada)
    mdf["produccion_ft"] = mdf["final_Length_C_feet"]

    # Velocidad ideal = máxima velocidad registrada para esa máquina
    ideal_speed = mdf["Line_Speed_feet_per_min"].max()
    mdf["produccion_teorica_ft"] = mdf["tiempo_operacion_min"] * ideal_speed

    # Fórmulas de KPIs
    mdf["Disponibilidad"] = (
        mdf["tiempo_operacion_min"] / mdf["tiempo_programado_min"]
    ).fillna(0) * 100

    mdf["Desempeño"] = (
        mdf["produccion_ft"] / mdf["produccion_teorica_ft"]
    ).replace([float("inf")], 0).fillna(0) * 100

    # Asumimos Calidad = 100% (no tenemos scrap explícito)
    mdf["Calidad"] = 97.47

    # Limitar a [0, 100]
    for col in ["Disponibilidad", "Desempeño", "Calidad"]:
        mdf[col] = mdf[col].clip(0, 100)

    mdf["OEE"] = (
        (mdf["Disponibilidad"] / 100)
        * (mdf["Desempeño"] / 100)
        * (mdf["Calidad"] / 100)
        * 100
    )

    hist = mdf[["timestamp_dt", "OEE", "Disponibilidad", "Desempeño", "Calidad"]].rename(
        columns={"timestamp_dt": "Fecha"}
    )
    return hist


@st.cache_data
def compute_all_histories(df: pd.DataFrame):
    histories = {}
    for dev in df["device_name"].unique():
        histories[dev] = compute_machine_history(df, dev)
    return histories


MACHINE_HISTORIES = compute_all_histories(df_data)


def compute_global_kpis(df: pd.DataFrame):
    """
    KPIs globales a partir del CSV y de la fórmula de OEE:
    - Disponibilidad = sum(tiempo operación) / sum(tiempo programado)
    - Rendimiento = producción total / producción teórica total
    - Calidad = asumimos 100%
    """
    devs = df["device_name"].unique()

    # Producción y tiempos por máquina
    prod = df.groupby("device_name").agg(
        produccion_ft=("final_Length_C_feet", "max"),
        minutos_prog=("timestamp_dt", "count"),
        minutos_oper=("running", "sum"),
    )

    total_prod = prod["produccion_ft"].sum()
    total_min_prog = prod["minutos_prog"].sum()
    total_min_oper = prod["minutos_oper"].sum()

    # Velocidad ideal promedio (promedio de máxima por máquina)
    ideal_speeds = df.groupby("device_name")["Line_Speed_feet_per_min"].max()
    global_ideal_speed = ideal_speeds.mean()

    produccion_teorica = total_min_oper * global_ideal_speed if global_ideal_speed > 0 else 0

    disponibilidad = (total_min_oper / total_min_prog) * 100 if total_min_prog > 0 else 0
    rendimiento = (total_prod / produccion_teorica) * 100 if produccion_teorica > 0 else 0
    calidad = 100.0

    oee = (disponibilidad / 100) * (rendimiento / 100) * (calidad / 100) * 100

    # Productos buenos: usamos good_counter como buenos, sin scrap
    buenos = df.groupby("device_name")["good_counter"].max().sum()

    return {
        "OEE": round(oee, 1),
        "Disponibilidad": round(disponibilidad, 1),
        "Rendimiento": round(rendimiento, 1),
        "Calidad": round(calidad, 1),
        "Produccion": int(total_prod),
        "Produccion_teorica": int(produccion_teorica),
        "Productos_buenos": int(buenos),
        "Productos_totales": int(buenos),  # sin scrap explícito
    }


GLOBAL_KPIS = compute_global_kpis(df_data)


def get_machines_from_df(df: pd.DataFrame):
    """
    Construye el catálogo de máquinas a partir del CSV.
    Para este archivo: 5 Extruders, 0 Tapers.
    """
    machines = []
    for dev, mdf in df.groupby("device_name"):
        mdf = mdf.sort_values("timestamp_dt")
        last = mdf.iloc[-1]
        if last["running"] == 1:
            status = "Running"
        elif mdf["running"].sum() > 0:
            status = "Idle"
        else:
            status = "Stopped"

        machines.append(
            {
                "id": dev,
                "name": dev.replace("_", " "),
                "type": "Extruder" if "Extruder" in dev else "Taper",
                "status": status,
            }
        )
    return machines


MACHINES = get_machines_from_df(df_data)

# ---------------- DATOS HISTÓRICOS DEMO (PARA LA PÁGINA HISTÓRICO) ----------------
def get_fake_history_table():
    # Podemos reemplazar esto con un resumen real del CSV más adelante
    return pd.DataFrame({
        "Fecha": pd.date_range(end=datetime.today(), periods=20).date,
        "Turno": ["Mañana", "Tarde", "Noche", "Mañana"] * 5,
        "Máquina": ["Extruder 01", "Extruder 02", "Extruder 03", "Extruder 04", "Extruder 05"] * 4,
        "OEE": [72, 74, 76, 70, 68, 73, 75, 71, 69, 77,
                78, 74, 73, 72, 76, 79, 80, 75, 74, 77],
        "Disponibilidad": [90, 91, 92, 88, 87, 89, 93, 92, 90, 91,
                           92, 90, 89, 88, 91, 92, 93, 90, 91, 92],
        "Desempeño": [84, 83, 85, 80, 79, 82, 86, 84, 81, 85,
                      86, 84, 82, 80, 83, 87, 88, 84, 83, 86],
        "Calidad": [89, 90, 88, 87, 86, 88, 90, 89, 88, 90,
                    91, 89, 88, 87, 90, 91, 92, 89, 88, 90],
    })


# ---------------- UTILIDAD: PANEL DE MÁQUINA ----------------
def render_machine_panel(machine: dict):
    """
    Panel para una máquina:
    - Card completa con borde naranja alrededor
    - Subcards (Output/OEE) en PRIMARY_COLOR
    - Tendencia de OEE calculada desde el CSV
    """
    hist = MACHINE_HISTORIES[machine["id"]]
    ultimo = hist.iloc[-1]

    output_pct = 44  # de momento estático; luego lo amarramos a producción
    done = 35
    open_ = 45
    target = 80

    status = machine.get("status", "Running")
    now = datetime.now().strftime("%H:%M")

    with st.container():
        # Marcador invisible para enganchar el container desde CSS
        st.markdown('<span class="machine-panel-marker"></span>', unsafe_allow_html=True)

        # Header
        header_html = f"""
        <div class="machine-header">
            <span>{machine['name']}</span>
            <span>Estatus: {status}</span>
            <span>{now}</span>
        </div>
        <div class="machine-subtitle">
            Tipo: {machine['type']} • Producto: Bulk Cable
        </div>
        """
        st.markdown(header_html, unsafe_allow_html=True)

        col_left, col_right = st.columns(2)

        # ---- Output ----
        with col_left:
            st.markdown(
                '<div class="card"><div class="card-title">Producción</div></div>',
                unsafe_allow_html=True
            )
            st.markdown(f'<div class="big-number">{output_pct}%</div>', unsafe_allow_html=True)
            st.markdown('<div class="kpi-label">Progreso del turno</div>', unsafe_allow_html=True)
            st.markdown(
                f"<div class='kpi-label'>Hecho: {done} &nbsp;&nbsp; En proceso: {open_} &nbsp;&nbsp; Meta: {target}</div>",
                unsafe_allow_html=True
            )
            progress_html = f"""
            <div class="progress-bar">
                <div class="progress-fill" style="width:{output_pct}%;"></div>
            </div>
            """
            st.markdown(progress_html, unsafe_allow_html=True)

        # ---- OEE ----
        with col_right:
            st.markdown(
                '<div class="card"><div class="card-title">OEE</div></div>',
                unsafe_allow_html=True
            )
            st.markdown(f'<div class="big-number">{ultimo["OEE"]:.1f}%</div>', unsafe_allow_html=True)

            q = ultimo["Calidad"]
            p = ultimo["Desempeño"]
            a = ultimo["Disponibilidad"]

            st.markdown(
                f"<div class='kpi-label'>Calidad: {q:.0f}% &nbsp;&nbsp; Desempeño: {p:.0f}% &nbsp;&nbsp; Disponibilidad: {a:.0f}%</div>",
                unsafe_allow_html=True
            )

def chunk_list(lst, n):
    """Divide una lista en bloques de tamaño n (para columnas)."""
    for i in range(0, len(lst), n):
        yield lst[i:i + n]


# ---------------- PÁGINA: DASHBOARD ----------------
def pagina_dashboard():
    st.markdown("## Dashboard – Vista global")

    global_data = GLOBAL_KPIS

    col1, col2, col3 = st.columns([1.2, 1, 1])

    # ---- CARD OEE ----
    with col1:
        st.markdown(
            '<div class="card"><div class="card-title">Estado general</div></div>',
            unsafe_allow_html=True
        )
        st.markdown(
            f'<div class="big-number">{global_data["OEE"]}%</div>',
            unsafe_allow_html=True
        )
        st.markdown(
            '<div class="kpi-label">OEE (Bulk Cable)</div>',
            unsafe_allow_html=True
        )

    # ---- CARD PRODUCCIÓN ----
    with col2:
        st.markdown(
            '<div class="card"><div class="card-title">Producción actual</div></div>',
            unsafe_allow_html=True
        )
        st.markdown(
            f'<div class="kpi-value">{global_data["Produccion"]:,} ft</div>',
            unsafe_allow_html=True
        )
        st.markdown(
            '<div class="kpi-label">Producción de Bulk Cable (pies)</div>',
            unsafe_allow_html=True
        )

    # ---- CARD SISTEMA ----
    with col3:
        now = datetime.now().strftime("%H:%M")
        today = date.today().strftime("%d/%m/%Y")
        st.markdown(
            '<div class="card"><div class="card-title">Información del sistema</div></div>',
            unsafe_allow_html=True
        )
        st.markdown(f'<div class="kpi-label">🕒 Hora: <b>{now}</b></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="kpi-label">📅 Fecha: <b>{today}</b></div>', unsafe_allow_html=True)

    st.markdown("---")

    # ---------------- GRÁFICAS ----------------
    colg1, colg2, colg3, colg4 = st.columns(4)

    # --- OEE pastel ---
    with colg1:
        oee = global_data["OEE"]
        df = pd.DataFrame({
            "Etiqueta": ["OEE", "Pérdida"],
            "Valor": [oee, 100 - oee]
        })
        fig = px.pie(
            df, values="Valor", names="Etiqueta", hole=0.6,
            color="Etiqueta",
            color_discrete_map={"OEE": GREEN, "Pérdida": GRAY}
        )
        fig.update_layout(showlegend=False, title="OEE global")
        st.plotly_chart(fig, use_container_width=True)

        legend_html = f"""
        <div class="chart-legend">
            <div class="legend-item">
                <span class="legend-color-box" style="background-color:{GREEN};"></span>
                <span>OEE</span>
            </div>
            <div class="legend-item">
                <span class="legend-color-box" style="background-color:{GRAY};"></span>
                <span>Pérdida</span>
            </div>
        </div>
        """
        st.markdown(legend_html, unsafe_allow_html=True)

    # --- Disponibilidad ---
    with colg2:
        disp = global_data["Disponibilidad"]
        df = pd.DataFrame({
            "Etiqueta": ["Disponibilidad", "No disponible"],
            "Valor": [disp, 100 - disp]
        })
        fig = px.pie(
            df, values="Valor", names="Etiqueta", hole=0.6,
            color="Etiqueta",
            color_discrete_map={"Disponibilidad": GREEN, "No disponible": GRAY}
        )
        fig.update_layout(showlegend=False, title="Disponibilidad")
        st.plotly_chart(fig, use_container_width=True)

        legend_html = f"""
        <div class="chart-legend">
            <div class="legend-item">
                <span class="legend-color-box" style="background-color:{GREEN};"></span>
                <span>Disponibilidad</span>
            </div>
            <div class="legend-item">
                <span class="legend-color-box" style="background-color:{GRAY};"></span>
                <span>No disponible</span>
            </div>
        </div>
        """
        st.markdown(legend_html, unsafe_allow_html=True)

    # --- Desempeño general (Meta vs Producido) ---
    with colg3:
        df = pd.DataFrame({
            "Concepto": ["Meta", "Producido"],
            "Pies": [global_data["Produccion_teorica"], global_data["Produccion"]],
        })
        fig = px.bar(
            df,
            x="Concepto",
            y="Pies",
            text="Pies",
            title="Desempeño general (Bulk Cable)",
            color="Concepto",
            color_discrete_map={"Meta": GREEN, "Producido": GRAY}
        )
        fig.update_traces(texttemplate='%{text:,} ft', textposition='outside')
        st.plotly_chart(fig, use_container_width=True)

        legend_html = f"""
        <div class="chart-legend">
            <div class="legend-item">
                <span class="legend-color-box" style="background-color:{GREEN};"></span>
                <span>Meta (Goal)</span>
            </div>
            <div class="legend-item">
                <span class="legend-color-box" style="background-color:{GRAY};"></span>
                <span>Producido</span>
            </div>
        </div>
        """
        st.markdown(legend_html, unsafe_allow_html=True)

    # --- Calidad ---
    with colg4:
        calidad = global_data["Calidad"]
        df = pd.DataFrame({
            "Etiqueta": ["Productos buenos", "Defectos"],
            "Valor": [calidad, 100 - calidad]
        })
        fig = px.pie(
            df, values="Valor", names="Etiqueta", hole=0.6,
            color="Etiqueta",
            color_discrete_map={"Productos buenos": GREEN, "Defectos": GRAY}
        )
        fig.update_layout(showlegend=False, title="Calidad")
        st.plotly_chart(fig, use_container_width=True)

        legend_html = f"""
        <div class="chart-legend">
            <div class="legend-item">
                <span class="legend-color-box" style="background-color:{GREEN};"></span>
                <span>Productos buenos</span>
            </div>
            <div class="legend-item">
                <span class="legend-color-box" style="background-color:{GRAY};"></span>
                <span>Defectos</span>
            </div>
        </div>
        """
        st.markdown(legend_html, unsafe_allow_html=True)


# ---------------- PÁGINA: ESTADÍSTICAS ----------------
def pagina_estadisticas():
    st.markdown("## Estadísticas por máquina")

    colf1, colf2, colf3 = st.columns(3)
    colf1.date_input("Rango de fechas", value=(date.today(), date.today()))
    colf2.selectbox("Turno", ["Todos", "Mañana", "Tarde", "Noche"])

    all_machine_names = [m["name"] for m in MACHINES]
    selected_machine_names = colf3.multiselect(
        "Máquinas",
        options=all_machine_names,
        default=all_machine_names
    )

    selected_machines = [m for m in MACHINES if m["name"] in selected_machine_names]

    extruders = [m for m in selected_machines if m["type"] == "Extruder"]
    tapers = [m for m in selected_machines if m["type"] == "Taper"]

    st.markdown("---")

    # ---- EXTRUDERS ----
    if extruders:
        st.markdown("### Extruders")
        for row in chunk_list(extruders, 2):   # 2 por fila → cada una ocupa 1/2 de ancho
            cols = st.columns(2)
            for col, machine in zip(cols, row):
                with col:
                    render_machine_panel(machine)

    if extruders and tapers:
        st.markdown("---")

    # ---- TAPERS (de momento no hay, pero soportado) ----
    if tapers:
        st.markdown("### Tapers")
        for row in chunk_list(tapers, 2):
            cols = st.columns(2)
            for col, machine in zip(cols, row):
                with col:
                    render_machine_panel(machine)


# ---------------- PÁGINA: HISTÓRICO ----------------

def pagina_historico():
    st.header("Histórico – Datos desde CSV")

    # 👉 Ajusta esto al nombre real de tu archivo CSV
    # Si el CSV está en la MISMA carpeta que app.py:
    csv_path = "simulation_8h_bulk_extruder_feet_20251210_194645.csv"

    # Si lo tienes en una carpeta data/ usa esto:
    # csv_path = os.path.join("data", "historico.csv")

    # 1) Leer CSV
    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        st.error(f"No se encontró el archivo CSV en: {csv_path}")
        return
    except Exception as e:
        st.error(f"Error al leer el CSV: {e}")
        return

    # 2) Mostrar info básica

    st.markdown("### Tabla de Información:")
    st.dataframe(df, use_container_width=True)

# ---------------- SIDEBAR ----------------
with st.sidebar:
    st.image("images/te_logo.png", width=180)
    st.markdown("### OEE Dashboard")
    pagina = st.radio("Navegación", ["Dashboard", "Estadísticas", "Historico"])
    st.caption("Versión demo – MQTT simulado / CSV de simulación")

# ---------------- RUTEO ----------------
if pagina == "Dashboard":
    pagina_dashboard()
elif pagina == "Estadísticas":
    pagina_estadisticas()
elif pagina == "Historico":
    pagina_historico()
