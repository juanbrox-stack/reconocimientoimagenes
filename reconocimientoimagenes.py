import streamlit as st
import pandas as pd
import requests
from io import BytesIO
from PIL import Image
from google import genai

# Configuración de la página
st.set_page_config(
    page_title="Extractor de Colores IA v2",
    page_icon="🎨",
    layout="wide"
)

st.markdown('<h2 style="font-weight: 700; color: #e2e8f0; margin-bottom: 0rem;">🎨 Extractor de Colores <span style="color:#06b6d4;">IA</span></h2>', unsafe_allow_html=True)
st.markdown('<p style="font-size: 0.9rem; color: #64748b; font-family: monospace; margin-bottom: 2rem;">Carga tu listado · Análisis Multimodal con Gemini 2.5 Flash</p>', unsafe_allow_html=True)

# --- BARRA LATERAL ---
with st.sidebar:
    st.header("⚙️ Configuración")
    api_key = st.text_input("Gemini API Key", type="password", value=st.secrets.get("GEMINI_API_KEY", ""))
    st.markdown("---")
    st.markdown("### 📄 Origen de Datos")
    
    # Selector para usar datos de prueba o subir archivo propio
    origen = st.radio("Selecciona origen de los productos:", ["Subir mi propio archivo (CSV / Excel)", "Usar datos de prueba"])

# --- FUNCIÓN DE ANÁLISIS DE IMAGEN ---
def analizar_color(url_imagen, key):
    try:
        response = requests.get(url_imagen, timeout=8)
        response.raise_for_status()
        img = Image.open(BytesIO(response.content))
        
        client = genai.Client(api_key=key)
        prompt = "¿Cuál es el color principal de este producto? Responde exclusivamente con 1 a 3 palabras en español (ej: Negro, Blanco, Rojo y negro). No añadas nada más."
        
        resultado = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[img, prompt]
        )
        return resultado.text.strip()
    except Exception:
        # Si falla la descarga o la IA, devolvemos un string vacío para rellenar a mano
        return ""

# --- CARGA DE DATOS ---
df_productos = pd.DataFrame()

if origen == "Usar datos de prueba":
    # Datos de muestra basados en tu HTML
    df_productos = pd.DataFrame([
        {"sku": "A70_EU01_120166", "url": "https://turaco.es/marketplaces/resources/imagenes/A70_EU01_120166/A70_EU01_120166_1_1500x1500.jpg"},
        {"sku": "A70_EU01_119667", "url": "https://turaco.es/marketplaces/resources/imagenes/A70_EU01_119667/A70_EU01_119667_1_1500x1500.jpg"},
        {"sku": "A90_EU01_001866", "url": "https://turaco.es/marketplaces/resources/imagenes/A90_EU01_001866/A90_EU01_001866_1_1500x1500.jpg"}
    ])
else:
    archivo_subido = st.file_uploader("Sube tu archivo de productos (las columnas deben llamarse obligatoriamente 'sku' y 'url')", type=["csv", "xlsx"])
    if archivo_subido:
        if archivo_subido.name.endswith('.csv'):
            df_productos = pd.read_csv(archivo_subido)
        else:
            df_productos = pd.read_excel(archivo_subido)
            
        # Normalizar nombres de columnas a minúsculas para evitar errores por mayúsculas
        df_productos.columns = [c.lower().strip() for c in df_productos.columns]

# --- PROCESAMIENTO ---
if df_productos.empty:
    st.info("💡 Por favor, selecciona los datos de prueba o sube tu archivo CSV/Excel en la barra lateral para comenzar.")
elif not api_key:
    st.warning("⚠️ Introduce tu Gemini API Key en la barra lateral para activar el análisis por IA.")
else:
    # Asegurar que las columnas necesarias existan
    if 'sku' not in df_productos.columns or 'url' not in df_productos.columns:
        st.error("❌ El archivo debe contener obligatoriamente una columna llamada 'sku' y otra llamada 'url'.")
    else:
        # Inicializar el estado de la tabla de resultados si no existe
        if "tabla_resultados" not in st.session_state:
            st.session_state.tabla_resultados = pd.DataFrame(columns=["SKU", "Imagen", "Color Detectado", "URL_Original"])

        col_btn, _ = st.columns([1, 3])
        with col_btn:
            btn_procesar = st.button("▶️ Procesar con IA", use_container_width=True)

        if btn_procesar:
            lista_resultados = []
            progreso = st.progress(0)
            status = st.empty()
            
            total = len(df_productos)
            for idx, row in df_productos.iterrows():
                status.text(f"Procesando {idx+1}/{total}: SKU {row['sku']}...")
                
                # Llamar a la IA
                color_ia = analizar_color(row['url'], api_key)
                
                lista_resultados.append({
                    "SKU": str(row['sku']),
                    "Imagen": row['url'],  # Pasamos la URL directamente para que Streamlit renderice la preview
                    "Color Detectado": color_ia,
                    "URL_Original": row['url']
                })
                progreso.progress((idx + 1) / total)
            
            status.text("✅ ¡Análisis por IA finalizado!")
            st.session_state.tabla_resultados = pd.DataFrame(lista_resultados)

        # --- TABLA EDITABLE Y PREVIEW ---
        if not st.session_state.tabla_resultados.empty:
            st.markdown("---")
            st.subheader("📝 Tabla de Resultados (Editable)")
            st.caption("💡 Si falta algún color (celda vacía) o quieres corregirlo, haz doble clic sobre la celda en la columna 'Color Detectado' para escribirlo manualmente.")
            
            # Usamos st.data_editor para permitir la edición manual y mostrar la preview de la imagen
            datos_editados = st.data_editor(
                st.session_state.tabla_resultados,
                column_config={
                    "SKU": st.column_config.TextColumn("SKU", disabled=True),
                    "Imagen": st.column_config.ImageColumn("Vista Previa (Imagen)", width="medium"), # Muestra la foto directamente en la tabla
                    "Color Detectado": st.column_config.TextColumn("Color Detectado (Haz doble clic para editar)", disabled=False),
                    "URL_Original": st.column_config.TextColumn("URL Completa", disabled=True)
                },
                hide_index=True,
                use_container_width=True
            )
            
            # Actualizar el estado de la sesión con los datos que el usuario edite en tiempo real
            st.session_state.tabla_resultados = datos_editados

            # Botón para exportar el resultado final corregido por el usuario
            csv = datos_editados.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="⬇️ Exportar CSV Final (Con correcciones manuales)",
                data=csv,
                file_name="colores_productos_corregidos.csv",
                mime="text/csv"
            )
