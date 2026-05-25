import streamlit as st
import pandas as pd
import requests
from io import BytesIO
from PIL import Image
from google import genai
from google.genai import types

# Configuración de la página al estilo "Dark Mode" tecnológico
st.set_page_config(
    page_title="Extractor de Colores IA",
    page_icon="🎨",
    layout="wide"
)

# Estilos personalizados para emular la interfaz limpia del HTML
st.markdown("""
    <style>
    .main-title { font-size: 2.2rem; font-weight: 700; color: #e2e8f0; margin-bottom: 0.2rem; }
    .subtitle { font-size: 0.9rem; color: #06b6d4; font-family: monospace; margin-bottom: 2rem; }
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">🎨 Extractor de Colores <span style="color:#06b6d4;">IA</span></div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Análisis Multimodal de Productos · Gemini 2.5 Flash</div>', unsafe_allow_html=True)

# --- BASE DE DATOS DE PRODUCTOS (Cargada desde tu HTML) ---
PRODUCTS = [
    {"sku":"A70_EU01_120166","url":"https://turaco.es/marketplaces/resources/imagenes/A70_EU01_120166/A70_EU01_120166_1_1500x1500.jpg"},
    {"sku":"A70_EU01_119667","url":"https://turaco.es/marketplaces/resources/imagenes/A70_EU01_119667/A70_EU01_119667_1_1500x1500.jpg"},
    {"sku":"A70_EU01_114518","url":"https://turaco.es/marketplaces/resources/imagenes/A70_EU01_114518/A70_EU01_114518_1_1500x1500.jpg"},
    {"sku":"A90_EU01_001866","url":"https://turaco.es/marketplaces/resources/imagenes/A90_EU01_001866/A90_EU01_001866_1_1500x1500.jpg"},
    {"sku":"A70_EU01_008572","url":"https://turaco.es/marketplaces/resources/imagenes/A70_EU01_008572/A70_EU01_008572_1_1500x1500.jpg"}
    # Puedes añadir aquí el resto de la lista de tu JSON si lo requieres de manera estática
]

# --- LATERAL: CONFIGURACIÓN Y CREDENCIALES ---
with st.sidebar:
    st.header("⚙️ Configuración")
    
    # Intentar obtener la API Key desde las variables de entorno, si no, pedirla en pantalla
    api_key = st.text_input("Gemini API Key", type="password", value=st.secrets.get("GEMINI_API_KEY", ""))
    
    st.markdown("---")
    st.markdown("### Modos de Entrada")
    modo = st.radio("Selecciona origen de datos:", ["Lista de SKUs Predefinida", "Introducir URL Manual"])

# --- LÓGICA DE PROCESAMIENTO CON GEMINI ---
def analizar_color(url_imagen, key):
    try:
        # 1. Descargar la imagen desde la URL
        response = requests.get(url_imagen, timeout=10)
        response.raise_for_status()
        img = Image.open(BytesIO(response.content))
        
        # 2. Inicializar cliente oficial de Gemini
        client = genai.Client(api_key=key)
        
        # 3. Llamar al modelo de visión con instrucciones precisas
        prompt = "¿Cuál es el color principal de este producto? Responde exclusivamente con 1 a 3 palabras en español (ej: Negro, Blanco, Rojo y negro, Azul marino). No añadas nada más."
        
        resultado = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[img, prompt]
        )
        return resultado.text.strip()
    except Exception as e:
        return f"Error: {str(e)}"

# --- INTERFAZ PRINCIPAL ---

if not api_key:
    st.warning("⚠️ Por favor, introduce tu Gemini API Key en la barra lateral para continuar.")
else:
    if modo == "Introducir URL Manual":
        st.subheader("🔗 Análisis Individual por URL")
        col1, col2 = st.columns([2, 1])
        
        with col1:
            sku_manual = st.text_input("SKU del Producto", value="PROD-MANUAL-01")
            url_manual = st.text_input("URL de la Imagen de Producto")
            btn_individual = st.button("▶ Analizar Producto")
            
        if btn_individual and url_manual:
            with st.spinner("Analizando imagen..."):
                color_detectado = analizar_color(url_manual, api_key)
                
                # Crear dataframe para mostrar el resultado en columnas
                df_resultado = pd.DataFrame([{
                    "SKU": sku_manual,
                    "Color Detectado": color_detectado,
                    "URL Imagen": url_manual
                }])
                
                with col1:
                    st.success("¡Análisis completado!")
                    st.dataframe(df_resultado, use_container_width=True)
                
                with col2:
                    try:
                        st.image(url_manual, caption=sku_manual, use_container_width=True)
                    except:
                        st.caption("No se pudo previsualizar la imagen.")

    elif modo == "Lista de SKUs Predefinida":
        st.subheader("📋 Procesamiento por Lotes (SKUs del Sistema)")
        
        # Convertir la lista predefinida a DataFrame para que el usuario elija cuáles procesar
        df_productos_base = pd.DataFrame(PRODUCTS)
        
        st.write(f"Se han detectado **{len(df_productos_base)}** productos en el sistema.")
        
        # Permitir al usuario filtrar cuántos procesar para no agotar cuotas
        max_productos = st.slider("Cantidad de productos a procesar", 1, len(df_productos_base), min(5, len(df_productos_base)))
        
        if st.button("▶ Iniciar Extracción Masiva"):
            resultados_lote = []
            
            # Barra de progreso dinámico
            progreso_bar = st.progress(0)
            status_text = st.empty()
            
            # Contenedor para ir mostrando la tabla en tiempo real
            tabla_viva = st.empty()
            
            for i, row in df_productos_base.head(max_productos).iterrows():
                status_text.text(f"Procesando {i+1}/{max_productos}: SKU {row['sku']}...")
                
                # Ejecutar análisis
                color = analizar_color(row['url'], api_key)
                
                # Guardar resultado
                resultados_lote.append({
                    "SKU": row['sku'],
                    "Color Detectado": color,
                    "URL Imagen": row['url']
                })
                
                # Actualizar elementos visuales
                progreso_bar.progress((i + 1) / max_productos)
                tabla_viva.dataframe(pd.DataFrame(resultados_lote), use_container_width=True)
                
            status_text.text("✅ ¡Procesamiento por lote finalizado!")
            
            # Permitir la descarga en CSV al terminar al igual que en tu HTML
            df_final = pd.DataFrame(resultados_lote)
            csv = df_final.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="⬇️ Exportar Resultados a CSV",
                data=csv,
                file_name="colores_productos_extracted.csv",
                mime="text/csv"
            )