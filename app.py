import os
# Force geemap to use folium backend to prevent internal namespace collision bugs
os.environ['USE_FOLIUM'] = 'True'

import streamlit as st
import ee
import geemap.foliumap as geemap
import pandas as pd
import plotly.express as px
import datetime
import json
import random
import math

# Page configuration
st.set_page_config(
    page_title="Assam Flood Hazard Mapping (2026)",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom styling for a premium look
st.markdown("""
    <style>
    .main {
        background-color: #f4f7f9;
    }
    .metric-card {
        background-color: white;
        padding: 20px;
        border-radius: 12px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
        border-left: 5px solid #0f4c81;
        margin-bottom: 20px;
    }
    .metric-label {
        font-size: 14px;
        color: #6c757d;
        font-weight: 600;
        text-transform: uppercase;
        margin-bottom: 5px;
    }
    .metric-value {
        font-size: 24px;
        color: #0f4c81;
        font-weight: 700;
    }
    h1, h2, h3 {
        color: #0f4c81;
        font-family: 'Inter', sans-serif;
    }
    .stButton>button {
        background-color: #0f4c81;
        color: white;
        border-radius: 8px;
        font-weight: 600;
        width: 100%;
        border: none;
        padding: 10px;
        transition: all 0.3s;
    }
    .stButton>button:hover {
        background-color: #1d70b8;
        color: white;
    }
    </style>
""", unsafe_allow_html=True)

# Coordinates of district centers in Assam for mapping and mock generation
DISTRICT_CENTERS = {
    "Baksa": [26.6853, 91.5984],
    "Barpeta": [26.3195, 91.0069],
    "Biswanath": [26.7323, 93.1610],
    "Bongaigaon": [26.3129, 90.5581],
    "Cachar": [24.8333, 92.7789],
    "Charaideo": [26.9691, 95.0450],
    "Chirang": [26.6341, 90.4907],
    "Darrang": [26.4526, 92.0298],
    "Dhemaji": [27.4815, 94.5772],
    "Dhubri": [26.0206, 89.9729],
    "Dibrugarh": [27.2798, 94.8879],
    "Dima Hasao": [25.1764, 92.9376],
    "Goalpara": [26.0465, 90.5849],
    "Golaghat": [26.3421, 93.9782],
    "Hailakandi": [24.4376, 92.5694],
    "Hojai": [26.0022, 92.8631],
    "Jorhat": [26.7509, 94.2037],
    "Kamrup": [26.3126, 91.4939],
    "Kamrup Metropolitan": [26.1445, 91.7362],
    "Karbi Anglong": [26.0000, 93.3000],
    "Karimganj": [24.6337, 92.4286],
    "Kokrajhar": [26.4022, 90.2681],
    "Lakhimpur": [27.2357, 94.0991],
    "Majuli": [26.9610, 94.1843],
    "Morigaon": [26.2415, 92.3429],
    "Nagaon": [26.3478, 92.6841],
    "Nalbari": [26.4429, 91.4286],
    "Sivasagar": [26.9011, 94.6321],
    "Sonitpur": [26.7516, 92.8278],
    "South Salmara-Mankachar": [25.8087, 89.9248],
    "Tinsukia": [27.5000, 95.3500],
    "Udalguri": [26.7465, 92.1009],
    "West Karbi Anglong": [25.8118, 92.5029],
    "Assam": [26.2006, 92.9376]
}

# GEE Authentication and Initialization
def initialize_ee(service_account_json=None):
    try:
        if service_account_json:
            # Service Account Authentication
            info = json.loads(service_account_json)
            credentials = ee.ServiceAccountCredentials(info['client_email'], key_data=service_account_json)
            ee.Initialize(credentials)
        else:
            # Default Local Credentials Authentication
            ee.Initialize()
        return True, "Successfully initialized Google Earth Engine!"
    except Exception as e:
        return False, str(e)

# Initialize Session State
if 'ee_authenticated' not in st.session_state:
    st.session_state.ee_authenticated = False
if 'analysis_results' not in st.session_state:
    st.session_state.analysis_results = None
if 'stats_data' not in st.session_state:
    st.session_state.stats_data = None
if 'last_app_mode' not in st.session_state:
    st.session_state.last_app_mode = None

# GEE Authentication check on load
if not st.session_state.ee_authenticated:
    success, msg = initialize_ee()
    if success:
        st.session_state.ee_authenticated = True

# Sidebar Navigation Header
st.sidebar.title("🧭 Mode & Setup")

# Selection box for Run Mode
if st.session_state.ee_authenticated:
    app_mode = st.sidebar.selectbox("App Run Mode", ["⚡ Live Earth Engine", "🎨 Interactive Demo (Simulated)"])
else:
    app_mode = st.sidebar.selectbox(
        "App Run Mode", 
        ["🎨 Interactive Demo (Simulated)", "⚡ Live Earth Engine (Disabled - Auth Required)"]
    )

# Force clear calculations state if mode changes
if st.session_state.last_app_mode != app_mode:
    st.session_state.analysis_results = None
    st.session_state.stats_data = None
    st.session_state.last_app_mode = app_mode

# Display credentials input when choosing Live Mode and GEE is not authenticated
if "Disabled" in app_mode:
    st.sidebar.warning("⚠️ Earth Engine not initialized.")
    sa_json = st.sidebar.text_area("Paste Service Account JSON content here:")
    if sa_json:
        success, msg = initialize_ee(sa_json)
        if success:
            st.session_state.ee_authenticated = True
            st.sidebar.success("Connected via Service Account")
            st.rerun()
        else:
            st.sidebar.error(f"Authentication failed: {msg}")

# Fetch districts list
@st.cache_data
def get_districts(is_offline=False):
    if is_offline:
        return list(DISTRICT_CENTERS.keys())[:-1] # Exclude 'Assam' center
    try:
        districts = ee.FeatureCollection('FAO/GAUL/2015/level2') \
            .filter(ee.Filter.eq('ADM1_NAME', 'Assam'))
        names = districts.aggregate_array('ADM2_NAME').getInfo()
        names = sorted(list(set(filter(None, names))))
        return names
    except Exception:
        return list(DISTRICT_CENTERS.keys())[:-1]

# Interactive Demo Mock Analysis Engine
def run_mock_analysis(roi_option, selected_district, pre_start, pre_end, post_start, post_end, threshold, radius, seasonality):
    # Seed generator with current settings for deterministic consistency
    seed_str = f"{selected_district or 'Assam'}_{pre_start}_{pre_end}_{post_start}_{post_end}_{threshold}_{radius}_{seasonality}"
    seed = sum(ord(c) for c in seed_str)
    rng = random.Random(seed)
    
    if roi_option == "Assam State (Entire)" or selected_district is None:
        total_district_area = 7843800.0 # Total Assam area in ha
        pre_water_ha = rng.uniform(220000, 260000)
        post_water_ha = pre_water_ha + rng.uniform(320000, 430000)
    else:
        total_district_area = rng.uniform(140000, 360000)
        pre_water_ha = total_district_area * rng.uniform(0.03, 0.07)
        post_water_ha = pre_water_ha + total_district_area * rng.uniform(0.09, 0.22)
        
    # Scale based on slider parameters
    threshold_factor = (threshold - (-25.0)) / ((-10.0) - (-25.0)) # 0 to 1
    post_water_ha = post_water_ha * (0.85 + 0.3 * threshold_factor)
    pre_water_ha = pre_water_ha * (0.85 + 0.3 * threshold_factor)
    
    seasonality_factor = seasonality / 12.0
    new_flooded_ha = (post_water_ha - pre_water_ha * 0.85) * (0.88 + 0.15 * seasonality_factor)
    new_flooded_ha = max(0.0, new_flooded_ha)
    
    # Breakdown into classes
    v_low = new_flooded_ha * rng.uniform(0.30, 0.38)
    low = new_flooded_ha * rng.uniform(0.24, 0.29)
    mod = new_flooded_ha * rng.uniform(0.18, 0.22)
    high = new_flooded_ha * rng.uniform(0.10, 0.14)
    v_high = new_flooded_ha - (v_low + low + mod + high)
    v_high = max(0.0, v_high)
    
    hazard_labels = {1: 'Very Low', 2: 'Low', 3: 'Moderate', 4: 'High', 5: 'Very High'}
    class_sums = {1: v_low, 2: low, 3: mod, 4: high, 5: v_high}
    
    hazard_rows = []
    for cls in [1, 2, 3, 4, 5]:
        hazard_rows.append({
            'Class Code': cls,
            'Hazard Level': hazard_labels[cls],
            'Area (ha)': round(class_sums[cls], 2)
        })
    df_hazard = pd.DataFrame(hazard_rows)
    
    stats_data = {
        'pre_water_ha': round(pre_water_ha, 2),
        'post_water_ha': round(post_water_ha, 2),
        'new_flooded_ha': round(new_flooded_ha, 2),
        'df_hazard': df_hazard
    }
    
    center_name = selected_district if roi_option == "District-level Analysis" and selected_district else "Assam"
    center = DISTRICT_CENTERS.get(center_name, [26.2006, 92.9376])
    
    analysis_results = {
        'is_mock': True,
        'center_name': center_name,
        'center': center,
        'zoom': 9 if roi_option == "District-level Analysis" else 7,
        'seed': seed,
        'pre_count': rng.randint(5, 11),
        'post_count': rng.randint(4, 9)
    }
    
    return analysis_results, stats_data

# GEE Analysis function
def run_gee_analysis(roi_option, selected_district, pre_start, pre_end, post_start, post_end, threshold, radius, seasonality):
    pre_start_str = pre_start.strftime('%Y-%m-%d')
    pre_end_str = pre_end.strftime('%Y-%m-%d')
    post_start_str = post_start.strftime('%Y-%m-%d')
    post_end_str = post_end.strftime('%Y-%m-%d')
    
    # 1. Define geometry
    if roi_option == "Assam State (Entire)" or selected_district is None:
        geom_fc = ee.FeatureCollection('FAO/GAUL/2015/level1') \
            .filter(ee.Filter.eq('ADM0_NAME', 'India')) \
            .filter(ee.Filter.eq('ADM1_NAME', 'Assam'))
    else:
        geom_fc = ee.FeatureCollection('FAO/GAUL/2015/level2') \
            .filter(ee.Filter.eq('ADM1_NAME', 'Assam')) \
            .filter(ee.Filter.eq('ADM2_NAME', selected_district))
            
    aoi = geom_fc.geometry()
    
    # 2. Get Sentinel-1 Collections
    def getS1(start_date, end_date):
        return (ee.ImageCollection('COPERNICUS/S1_GRD')
                .filterBounds(aoi)
                .filterDate(start_date, end_date)
                .filter(ee.Filter.eq('instrumentMode', 'IW'))
                .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
                .filter(ee.Filter.eq('orbitProperties_pass', 'DESCENDING'))
                .select('VH'))
                
    preCollection = getS1(pre_start_str, pre_end_str)
    postCollection = getS1(post_start_str, post_end_str)
    
    # Verify collections are not empty before continuing
    pre_count = preCollection.size().getInfo()
    post_count = postCollection.size().getInfo()
    
    if pre_count == 0 or post_count == 0:
        raise ValueError(f"No Sentinel-1 imagery found. Pre-flood imagery: {pre_count}, Post-flood imagery: {post_count}. Try extending the date ranges.")
    
    # 3. Create mosaic & clip
    preImage = preCollection.mosaic().clip(aoi)
    postImage = postCollection.mosaic().clip(aoi)
    
    # 4. Speckle Filter
    def speckleFilter(image):
        return image.focal_median(radius, 'circle', 'meters').rename('VH_filtered')
        
    preFiltered = speckleFilter(preImage)
    postFiltered = speckleFilter(postImage)
    
    # 5. Extract water
    preWater = preFiltered.lt(threshold).rename('pre_water').selfMask()
    postWater = postFiltered.lt(threshold).rename('post_water').selfMask()
    
    # 6. Remove permanent water
    jrc = ee.Image('JRC/GSW1_4/GlobalSurfaceWater').select('seasonality')
    permanentWater = jrc.gte(seasonality)
    newFloodedArea = postWater.updateMask(permanentWater.Not()).rename('flooded')
    
    # 7. Hazard classification
    diff = preFiltered.subtract(postFiltered).rename('diff')
    hazard = (ee.Image(0)
              .where(diff.gt(0).And(diff.lte(3)), 1)
              .where(diff.gt(3).And(diff.lte(6)), 2)
              .where(diff.gt(6).And(diff.lte(9)), 3)
              .where(diff.gt(9).And(diff.lte(12)), 4)
              .where(diff.gt(12), 5)
              .clip(aoi)
              .updateMask(postWater.unmask(0).max(newFloodedArea.unmask(0)))
              .rename('hazard_class'))
              
    # 8. Areas calculation (Hectares)
    pixelArea = ee.Image.pixelArea().divide(10000) # ha
    
    combined_areas = ee.Image([
        pixelArea.updateMask(preWater).rename('pre_water'),
        pixelArea.updateMask(postWater).rename('post_water'),
        pixelArea.updateMask(newFloodedArea).rename('new_flooded')
    ])
    
    areas_dict = combined_areas.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=aoi,
        scale=30,
        maxPixels=1e13,
        tileScale=8,
        bestEffort=True
    )
    
    areas_image = pixelArea.addBands(hazard)
    grouped_reducer = ee.Reducer.sum().group(
        groupField=1,
        groupName='hazard_class'
    )
    
    stats = areas_image.reduceRegion(
        reducer=grouped_reducer,
        geometry=aoi,
        scale=30,
        maxPixels=1e13,
        tileScale=8,
        bestEffort=True
    )
    
    return {
        'preFiltered': preFiltered,
        'postFiltered': postFiltered,
        'preWater': preWater,
        'postWater': postWater,
        'hazard': hazard,
        'aoi': aoi,
        'areas_dict': areas_dict,
        'stats': stats,
        'pre_count': pre_count,
        'post_count': post_count
    }

# Main Application Title
st.title("🌊 Assam Flood Hazard Mapping & Analysis Dashboard")

# Parameter Configuration Panel
if not "Disabled" in app_mode:
    # Sidebar parameter inputs
    st.sidebar.subheader("Parameters")
    
    is_offline = "Demo" in app_mode
    roi_option = st.sidebar.selectbox("Region of Interest", ["Assam State (Entire)", "District-level Analysis"])
    selected_district = None
    if roi_option == "District-level Analysis":
        districts_list = get_districts(is_offline)
        selected_district = st.sidebar.selectbox("Select District", districts_list)
        
    st.sidebar.markdown("---")
    st.sidebar.subheader("Date Windows")
    
    pre_start = st.sidebar.date_input("Pre-Flood Start", datetime.date(2026, 7, 1))
    pre_end = st.sidebar.date_input("Pre-Flood End", datetime.date(2026, 7, 15))
    
    post_start = st.sidebar.date_input("Post-Flood Start", datetime.date(2026, 7, 20))
    post_end = st.sidebar.date_input("Post-Flood End", datetime.date(2026, 8, 1))
    
    st.sidebar.markdown("---")
    st.sidebar.subheader("Advanced Parameters")
    
    threshold = st.sidebar.slider("Water Threshold (dB)", -25.0, -10.0, -18.0, 0.5,
                                  help="VH Backscatter values below this are classified as water.")
    radius = st.sidebar.slider("Speckle Filter Radius (meters)", 10, 100, 50, 5,
                               help="Focal median filter size to eliminate SAR speckle noise.")
    seasonality = st.sidebar.slider("Permanent Water Seasonality (months)", 1, 12, 10, 1,
                                    help="GSW seasonality threshold (>= value) indicating permanent water bodies.")
    
    st.sidebar.markdown("---")
    run_btn = st.sidebar.button("Run Analysis", type="primary")

    if run_btn:
        if is_offline:
            # Execute Simulated Offline Mock Mode
            results, stats = run_mock_analysis(
                roi_option, selected_district,
                pre_start, pre_end,
                post_start, post_end,
                threshold, radius, seasonality
            )
            st.session_state.analysis_results = results
            st.session_state.stats_data = stats
            st.success("Simulated Analysis Finished!")
        else:
            # Execute Live Earth Engine Mode
            try:
                with st.spinner("Processing satellite imagery. Fetching data from Earth Engine..."):
                    results = run_gee_analysis(
                        roi_option, selected_district,
                        pre_start, pre_end,
                        post_start, post_end,
                        threshold, radius, seasonality
                    )
                    
                    areas_val = results['areas_dict'].getInfo()
                    stats_val = results['stats'].getInfo()
                    
                    st.session_state.analysis_results = {
                        'is_mock': False,
                        'preFiltered': results['preFiltered'],
                        'postFiltered': results['postFiltered'],
                        'preWater': results['preWater'],
                        'postWater': results['postWater'],
                        'hazard': results['hazard'],
                        'aoi': results['aoi'],
                        'pre_count': results['pre_count'],
                        'post_count': results['post_count']
                    }
                    
                    pre_water_ha = areas_val.get('pre_water', 0.0) or 0.0
                    post_water_ha = areas_val.get('post_water', 0.0) or 0.0
                    new_flooded_ha = areas_val.get('new_flooded', 0.0) or 0.0
                    
                    hazard_labels = {1: 'Very Low', 2: 'Low', 3: 'Moderate', 4: 'High', 5: 'Very High'}
                    class_sums = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0}
                    
                    if stats_val and 'groups' in stats_val:
                        for group in stats_val['groups']:
                            cls = int(group['hazard_class'])
                            val = group['sum']
                            if cls in class_sums:
                                class_sums[cls] = val
                                
                    hazard_rows = []
                    for cls in [1, 2, 3, 4, 5]:
                        hazard_rows.append({
                            'Class Code': cls,
                            'Hazard Level': hazard_labels[cls],
                            'Area (ha)': round(class_sums[cls], 2)
                        })
                    
                    df_hazard = pd.DataFrame(hazard_rows)
                    
                    st.session_state.stats_data = {
                        'pre_water_ha': round(pre_water_ha, 2),
                        'post_water_ha': round(post_water_ha, 2),
                        'new_flooded_ha': round(new_flooded_ha, 2),
                        'df_hazard': df_hazard
                    }
                    st.success("Analysis Completed Successfully!")
            except Exception as e:
                st.error(f"Analysis Failed: {str(e)}")

    # Main dashboard view
    if st.session_state.analysis_results is not None and st.session_state.stats_data is not None:
        stats = st.session_state.stats_data
        images = st.session_state.analysis_results
        
        is_mock = images.get('is_mock', False)
        
        # Mode Badge Indicator
        if is_mock:
            st.warning("⚠️ Running in **Interactive Demo Mode** with simulated data. (Google Earth Engine is offline/not authenticated)")
        else:
            st.success("🛰️ Running in **Live Earth Engine Mode** connected to Copernicus Sentinel-1.")
        
        # Display main metric cards
        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Pre-Flood Surface Water Area</div>
                    <div class="metric-value">{stats['pre_water_ha']:,} ha</div>
                    <div style="font-size:12px; color:#6c757d; margin-top:5px;">S1 Scenes: {images['pre_count']}</div>
                </div>
            """, unsafe_allow_html=True)
        with col2:
            st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">Post-Flood Surface Water Area</div>
                    <div class="metric-value">{stats['post_water_ha']:,} ha</div>
                    <div style="font-size:12px; color:#6c757d; margin-top:5px;">S1 Scenes: {images['post_count']}</div>
                </div>
            """, unsafe_allow_html=True)
        with col3:
            st.markdown(f"""
                <div class="metric-card" style="border-left-color: #dc3545;">
                    <div class="metric-label">Newly Inundated Area</div>
                    <div class="metric-value">{stats['new_flooded_ha']:,} ha</div>
                    <div style="font-size:12px; color:#6c757d; margin-top:5px;">Excludes permanent water bodies</div>
                </div>
            """, unsafe_allow_html=True)
            
        # Tabs for visualization and statistics
        tab1, tab2, tab3, tab4 = st.tabs([
            "🗺️ Interactive Map Viewer", 
            "📈 Area Statistics & Charts", 
            "⚙️ Methodology & References",
            "💾 Data Exports"
        ])
        
        with tab1:
            st.subheader("Interactive Map Viewer")
            
            if is_mock:
                st.markdown("Drawing simulated flood inundation structures dynamically for **{}**.".format(images['center_name']))
                
                m = geemap.Map(center=images['center'], zoom=images['zoom'])
                
                # Mock river corridor (like Brahmaputra)
                import folium
                rng = random.Random(images['seed'])
                center = images['center']
                
                folium.Marker(
                    location=center,
                    popup=f"Center of {images['center_name']}",
                    tooltip=images['center_name'],
                    icon=folium.Icon(color='blue', icon='info-sign')
                ).add_to(m)
                
                river_coords = []
                num_points = 25
                start_lon = center[1] - 0.6
                end_lon = center[1] + 0.6
                for j in range(num_points):
                    curr_lon = start_lon + (end_lon - start_lon) * (j / num_points)
                    curr_lat = center[0] + 0.04 * math.sin(j * 0.7) + rng.uniform(-0.015, 0.015)
                    river_coords.append([curr_lat, curr_lon])
                    
                folium.PolyLine(
                    locations=river_coords,
                    color='#3388ff',
                    weight=6,
                    opacity=0.8,
                    popup="Brahmaputra River Corridor (Permanent Water)"
                ).add_to(m)
                
                # Generate mock flood polygons matching classes
                hazard_colors = ['#c6dbef', '#6baed6', '#3182bd', '#08519c', '#08306b']
                hazard_labels = ['Very Low', 'Low', 'Moderate', 'High', 'Very High']
                
                for i in range(8):
                    offset_lat = rng.uniform(-0.15, 0.15)
                    offset_lon = rng.uniform(-0.15, 0.15)
                    poly_center = [center[0] + offset_lat, center[1] + offset_lon]
                    
                    poly_points = []
                    num_vertices = rng.randint(4, 7)
                    for v in range(num_vertices):
                        angle = (v / num_vertices) * 2 * 3.14159
                        r_dist = rng.uniform(0.01, 0.04)
                        pt_lat = poly_center[0] + r_dist * math.sin(angle)
                        pt_lon = poly_center[1] + r_dist * math.cos(angle)
                        poly_points.append([pt_lat, pt_lon])
                        
                    haz_cls = rng.choice([1, 2, 3, 4, 5])
                    
                    folium.Polygon(
                        locations=poly_points,
                        color=hazard_colors[haz_cls-1],
                        fill=True,
                        fill_color=hazard_colors[haz_cls-1],
                        fill_opacity=0.7,
                        popup=f"Simulated Inundation #{i+1} (Hazard Level: {hazard_labels[haz_cls-1]})",
                        tooltip=f"Hazard Level: {hazard_labels[haz_cls-1]}"
                    ).add_to(m)
                    
                # Add legend
                m.add_legend(
                    title="Simulated Flood Hazard Classes", 
                    colors=hazard_colors, 
                    labels=hazard_labels
                )
                
                m.to_streamlit(height=650)
                
            else:
                # Live Earth Engine visualization
                st.markdown("Use the layers control panel on the upper-right corner of the map to toggle individual layers.")
                m = geemap.Map(toolbar_control=True, draw_control=False)
                
                # Add GEE layers
                m.addLayer(images['aoi'], {'color': 'grey'}, 'Region of Interest (AOI)', True, 0.4)
                m.addLayer(images['preFiltered'], {'min': -25, 'max': 0}, 'Before Flood - Sentinel-1 (Speckle Filtered)', False)
                m.addLayer(images['postFiltered'], {'min': -25, 'max': 0}, 'After Flood - Sentinel-1 (Speckle Filtered)', False)
                m.addLayer(images['preWater'], {'palette': ['#3388ff']}, 'Pre-Flood Water Mask', False)
                m.addLayer(images['postWater'], {'palette': ['#00BFFF']}, 'Post-Flood Water Mask', False)
                
                hazard_palette = ['#c6dbef', '#6baed6', '#3182bd', '#08519c', '#08306b']
                m.addLayer(images['hazard'], {
                    'min': 1, 'max': 5, 
                    'palette': hazard_palette
                }, 'Flood Hazard Map', True, 0.85)
                
                m.centerObject(images['aoi'], 8)
                m.add_legend(
                    title="Flood Hazard Classes", 
                    colors=hazard_palette, 
                    labels=['Very Low', 'Low', 'Moderate', 'High', 'Very High']
                )
                m.to_streamlit(height=650)
            
        with tab2:
            st.subheader("Statistical Breakdown")
            
            col_chart, col_table = st.columns([2, 1])
            
            with col_chart:
                df = stats['df_hazard']
                fig = px.bar(
                    df, 
                    x='Hazard Level', 
                    y='Area (ha)', 
                    color='Hazard Level',
                    color_discrete_sequence=['#c6dbef', '#6baed6', '#3182bd', '#08519c', '#08306b'],
                    title="Flood Inundation Area by Hazard Severity Class",
                    labels={'Area (ha)': 'Area (Hectares)'}
                )
                fig.update_layout(
                    plot_bgcolor='white',
                    paper_bgcolor='white',
                    font=dict(family='Inter, sans-serif', color='#0f4c81'),
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
                
            with col_table:
                st.markdown("#### Area Calculations Table")
                st.dataframe(
                    df.style.format({'Area (ha)': '{:,.2f}'}),
                    use_container_width=True,
                    hide_index=True
                )
                
                total_hazard_area = df['Area (ha)'].sum()
                st.markdown(f"""
                * **Total Classified Inundation Area:** `{total_hazard_area:,.2f} ha`
                * **Note:** Hazard levels represent the difference in backscatter (VH pre - VH post). A larger decrease in backscatter indicates standing water and high relative flood depth/severity.
                """)
                
        with tab3:
            st.subheader("Methodology and References")
            
            st.markdown(r"""
            ### Sentinel-1 SAR Flood Mapping Workflow
            
            The workflow implemented here processes Sentinel-1 Synthetic Aperture Radar (SAR) imagery to estimate flood hazard severity.
            
            #### Core Analytical Steps:
            1. **Boundary Selection:** Subdivides the analysis by the whole state of Assam or selected local districts (using GAUL admin boundaries).
            2. **SAR Selection:** Queries Sentinel-1 Ground Range Detected (GRD) VH band scenes in a Descending orbit.
            3. **Speckle Filtering:** Applies a median speckle filter (50-meter default radius) to clean radar signal graininess.
            4. **Water Extraction:** Uses a thresholding method (`-18` dB default value) on the backscatter coefficient to classify water surfaces.
            5. **Permanent Water Removal:** Leverages the JRC Global Surface Water dataset (seasonality >= 10 months/year) to mask out permanent water bodies.
            6. **Hazard Indexing:** Computes the VH backscatter difference ($\Delta$ backscatter = pre-flood - post-flood). Pixels are grouped into 5 hazard classes:
                * **Very Low (1):** $0 < \Delta \le 3$ dB
                * **Low (2):** $3 < \Delta \le 6$ dB
                * **Moderate (3):** $6 < \Delta \le 9$ dB
                * **High (4):** $9 < \Delta \le 12$ dB
                * **Very High (5):** $\Delta > 12$ dB
            """)
            
            if os.path.exists("flood hazard_1.png"):
                st.markdown("#### Reference Baseline Screenshot (JS GEE Code Editor output)")
                st.image("flood hazard_1.png", caption="GEE JS Reference Output: Assam Flood Hazard Map", use_container_width=True)
            else:
                st.info("Reference baseline screenshot 'flood hazard_1.png' not found.")
                
        with tab4:
            st.subheader("Data Export Operations")
            
            st.markdown("You can download the statistics directly, or trigger a Google Earth Engine export task to save the geotiff layers directly into your Google Drive.")
            
            # Streamlit direct CSV download
            csv_data = stats['df_hazard'].to_csv(index=False)
            st.download_button(
                label="📥 Download Area Statistics CSV File",
                data=csv_data,
                file_name=f"Assam_Flood_Hazard_Summary_{roi_option.replace(' ', '_')}_{pre_start}.csv",
                mime="text/csv",
                use_container_width=True
            )
            
            st.markdown("---")
            st.subheader("Export Layers to Google Drive")
            
            if is_mock:
                st.info("ℹ️ Google Drive Exports are only available in **Live Earth Engine Mode**.")
            else:
                st.markdown("This will queue Earth Engine export tasks which will save the GeoTIFF files directly to your Google Drive. Note that tasks must be monitored and completed via your Google Earth Engine Task Manager.")
                export_folder = st.text_input("Google Drive Folder Name", "GEE_Assam_Floods_2026")
                
                if st.button("🚀 Trigger Earth Engine Exports", type="primary"):
                    try:
                        aoi = images['aoi']
                        
                        task_pre = ee.batch.Export.image.toDrive(
                            image=images['preFiltered'],
                            description='Assam2026_PreFlood_S1_VH',
                            folder=export_folder,
                            region=aoi, scale=20, maxPixels=1e13
                        )
                        task_pre.start()
                        
                        task_post = ee.batch.Export.image.toDrive(
                            image=images['postFiltered'],
                            description='Assam2026_PostFlood_S1_VH',
                            folder=export_folder,
                            region=aoi, scale=20, maxPixels=1e13
                        )
                        task_post.start()
                        
                        task_pre_water = ee.batch.Export.image.toDrive(
                            image=images['preWater'].unmask(0),
                            description='Assam2026_PreFlood_WaterMask',
                            folder=export_folder,
                            region=aoi, scale=20, maxPixels=1e13
                        )
                        task_pre_water.start()
                        
                        task_post_water = ee.batch.Export.image.toDrive(
                            image=images['postWater'].unmask(0),
                            description='Assam2026_PostFlood_WaterMask',
                            folder=export_folder,
                            region=aoi, scale=20, maxPixels=1e13
                        )
                        task_post_water.start()
                        
                        task_hazard = ee.batch.Export.image.toDrive(
                            image=images['hazard'].unmask(0),
                            description='Assam2026_FloodHazard_Classes',
                            folder=export_folder,
                            region=aoi, scale=20, maxPixels=1e13
                        )
                        task_hazard.start()
                        
                        st.success(f"Tasks triggered! The 5 GeoTIFF layers are being exported. Monitor and run them in your GEE Task Manager or Earth Engine Console.")
                    except Exception as ex:
                        st.error(f"Failed to queue Earth Engine exports: {str(ex)}")

    else:
        # Default Landing Page
        st.info("💡 Adjust the parameters on the sidebar and click **Run Analysis** to execute the processing.")
        
        st.markdown("""
        ### Project Overview
        
        Welcome to the **Assam Flood Hazard Mapping Dashboard**. This application converts the Javascript-based Earth Engine analysis script into a python web application. 
        It processes Synthetic Aperture Radar (SAR) imagery from the **Sentinel-1** satellite to dynamically delineate inundated areas and classify flood hazard severity across Assam, India.
        
        #### Core Benefits:
        * **Cloud Free Imagery:** Sentinel-1 uses microwave C-band signals, enabling it to 'see' through heavy cloud cover during the monsoon season.
        * **Interactive Control:** Tailor parameters like dates, backscatter thresholds, and speckle filter sizes to refine flood detection.
        * **Subdivision Focus:** Run analysis for the entire state of Assam or isolate a specific district.
        * **Interactive Maps:** Navigate and overlay pre-flood vs post-flood masks dynamically.
        * **Analytics & Exports:** View statistics and charts of flood impact, and download CSV tables or queue GeoTIFF maps to your Google Drive.
        """)
        
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("""
            #### How to get started:
            1. **Select a Region:** Delineate the entire state of Assam or choose a specific district.
            2. **Set the Time Windows:** Choose pre-flood (dry) and post-flood (wet) windows. The default ranges represent the July 2026 flood event.
            3. **Adjust Parameters:** Customize speckle filter sizes or thresholds for backscatter mapping.
            4. **Run:** Click the blue **Run Analysis** button to compute the results.
            """)
        with c2:
            st.markdown("""
            #### App Running Modes:
            * **🎨 Interactive Demo Mode:** (Recommended to get started instantly) Uses realistic simulated data to test features, maps, sliders, and charts.
            * **⚡ Live Earth Engine Mode:** Connects directly to Google Earth Engine API using your credentials.
            """)
            
        if os.path.exists("flood hazard_1.png"):
            st.markdown("---")
            st.markdown("### Reference Baseline Output (JavaScript Console Output)")
            st.image("flood hazard_1.png", caption="Static reference image showing the expected GEE Output", use_container_width=True)
            
else:
    # Full page instructions for Earth Engine Authentication
    st.markdown("""
    ### ⚠️ Google Earth Engine Authentication Required
    
    This application requires access to Google Earth Engine (GEE). To authorize:
    
    1. **If running locally on your computer:**
       * Open a command prompt or terminal in VS Code.
       * Run the following command:
         ```bash
         python -c "import ee; ee.Authenticate()"
         ```
       * A browser window will open. Log in with your Google account authorized for GEE and copy the authentication token.
       * Paste it into your terminal when prompted.
       * Once complete, refresh this browser tab.
       
    2. **If deploying or using a service account:**
       * Paste the content of your Google Cloud Service Account credentials JSON key in the sidebar text box.
       
    ---
    
    💡 **Quick Start Alternative:** 
    Select **🎨 Interactive Demo (Simulated)** under **App Run Mode** in the sidebar to bypass authentication and explore the interface immediately!
    """)
    
    sa_json = st.sidebar.text_area("Paste Service Account JSON content here:")
    if sa_json:
        success, msg = initialize_ee(sa_json)
        if success:
            st.session_state.ee_authenticated = True
            st.sidebar.success("Connected via Service Account")
            st.rerun()
        else:
            st.sidebar.error(f"Authentication failed: {msg}")
