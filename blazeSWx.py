import os
import re
import streamlit as st
from datetime import datetime
from pypdf import PdfReader
from pyecharts.charts import Line
from pyecharts import options as opts
from streamlit_echarts import st_echarts
from PIL import Image
import fitz  # PyMuPDF
import io
import streamviz
from matplotlib import pyplot as plt


# Create MUF vs. Distance plot
def combined_graph(muf_values, fot_values, distances):
    fig, ax1 = plt.subplots(figsize=(10, 6))
    
    # Plot MUF values
    ax1.plot(distances, muf_values, marker='o', color='b', label='MUF (MHz)')
    
    # Plot FOT values
    ax1.plot(distances, fot_values, marker='o', color='r', label='FOT (MHz)')
    
    # Set labels and title
    ax1.set_xlabel('Distance (Km)')
    ax1.set_ylabel('Frequency (MHz)')
    ax1.tick_params(axis='y', labelcolor='b')
    
    # Add legend
    ax1.legend(loc='upper left')
    
    # Add grid
    ax1.grid(True)
    
    # Update title for Streamlit display
    st.markdown("""
            <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
                <h2 style="font-size: 32px; margin: 0;">Maximum Usable Frequency & Optimum Traffic Frequency at Various Distances:</h2>
            </div>
            """, unsafe_allow_html=True)
    
    # Display plot in Streamlit
    st.pyplot(fig)

def list_pdfs(directory):
    pdf_files = [f for f in os.listdir(directory) if f.endswith('.pdf')]
    pdf_dates = []
    for pdf in pdf_files:
        try:
            # Assuming filenames include date in YYYY-MM-DD format
            date_str = pdf.split('_')[0]  # Example: '2024-09-15_report.pdf'
            date = datetime.strptime(date_str, '%Y-%m-%d').date()
            pdf_dates.append((date, pdf))
        except ValueError:
            continue
    return sorted(pdf_dates, key=lambda x: x[0])

def extract_text_from_pdf(pdf_file):
    reader = PdfReader(pdf_file)
    text = ""
    for page in reader.pages:
        text += page.extract_text() or ""
    return text

def extract_discussion_section(text):
    # Define the pattern to match the DISCUSSION section and capture all additional paragraphs
    pattern = r'DISCUSSION:\s*((?:.*?\n)+?)(?=\n[A-Z]|\Z)'
    match = re.search(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return "DISCUSSION section not found."

def parse_extracted_text(text):
    data = {}
    try:
        # Extract Total Electron Content (TEC)
        tec_match = re.search(r'Total Electron Content \(TEC\)\s*(\d+)\s*TECU', text)
        data['TEC'] = int(tec_match.group(1)) if tec_match else None

        # Extract K-index
        k_index_match = re.search(r'K-index\s*(\d+)\s*\(.*?\)', text)
        data['K_index'] = float(k_index_match.group(1)) if k_index_match else None

        # Extract Total Field (F) (Son/Isb)
        total_field_match = re.search(r'Total Field \(F\) \(SON/ISB\)\s*(\d+)/(\d+)\s*nT', text, re.IGNORECASE)
        if total_field_match:
            data['Total_Field_Son'] = int(total_field_match.group(1))
            data['Total_Field_Isb'] = int(total_field_match.group(2))
        else:
            data['Total_Field_Son'] = data['Total_Field_Isb'] = None

        # Extract Sunspot Number (SN)
        sunspot_match = re.search(r'Sunspot Number \(SN\)\s*(\d+)', text)
        data['Sunspot_Number'] = int(sunspot_match.group(1)) if sunspot_match else None

        # Extract Solar radio flux (F10.7)
        radio_flux_match = re.search(r'Solar radio flux \(F10\.7\)\s*(\d+)\s*sfu', text)
        data['Radio_Flux'] = int(radio_flux_match.group(1)) if radio_flux_match else None

        # Extract Solar wind speed
        solar_wind_speed_match = re.search(r'Solar wind speed\s*(\d+\.?\d*)\s*km/s', text)
        data['Solar_Wind_Speed'] = float(solar_wind_speed_match.group(1)) if solar_wind_speed_match else None

        
        # Adjusting regex for spacing issues and flexible flare classification
        xray_flares_match = re.search(r'Solar x\s*-\s*ray flares\s*([A-Z]\d+\.?\d*)', text, re.IGNORECASE)
        data['X_ray_Flares'] = str(xray_flares_match.group(1)) if xray_flares_match else None

        # Extract the section containing IMF data
        try:
            imf_section_match = re.search(
                r'Z Component of Field \(Bz\)\s*([\+\-]?\d+\.?\d*)\s*nT[\s\S]*?([\+\-]?\d+\.?\d*)\s*nT', text
            )
            if imf_section_match:
                data['IMF_Total_Field_Bt'] = float(imf_section_match.group(2))
                data['IMF_Z_Component_Bz'] = float(imf_section_match.group(1))
            else:
                data['IMF_Total_Field_Bt'] = data['IMF_Z_Component_Bz'] = None
        except AttributeError:
            data['IMF_Total_Field_Bt'] = data['IMF_Z_Component_Bz'] = None

        # Extract Critical Frequency of F2 Layer (foF2)
        foF2_match = re.search(r'Critical Frequency of F2 layer\s*\(foF2\)\s*(\d+\.?\d*)\s*MHz', text)
        data['foF2'] = float(foF2_match.group(1)) if foF2_match else None

        try:
            # Extract Virtual Height of F2 Layer (h F2)
            h_F2_match = re.search(r'Virtual Height of F2 layer\s*\(\s*h[`\'’]?F2\)\s*(\d+\.?\d*)\s*km', text)
            data['h_F2'] = float(h_F2_match.group(1)) if h_F2_match else None
        except AttributeError:
            data['h_F2'] = None

        # Extract MUF values
        muf_match = re.search(r'MUF\s*\(MHz\)\s*([\d\.]+(?:\s+[\d\.]+)*)', text)
        if muf_match:
            muf_values = muf_match.group(1).split()
            data['MUF'] = [float(value) for value in muf_values]
        else:
            data['MUF'] = None

        # Extract FOT values
        fot_match = re.search(r'FOT\s*\(MHz\)\s*([\d\.]+(?:\s+[\d\.]+)*)', text)
        if fot_match:
            fot_values = fot_match.group(1).split()
            data['FOT'] = [float(value) for value in fot_values]
        else:
            data['FOT'] = None
            
        # Extract distance values
        distance_match = re.search(r'Distance\s*\(Km\)\s*([\d\s]+)', text)
        if distance_match:
            distance_values = distance_match.group(1).split()
            data['Distance'] = [int(value) for value in distance_values]
        else:
            data['Distance'] = None

    except AttributeError:
        data = {key: None for key in ['TEC', 'K_index', 'Total_Field_Son', 'Total_Field_Isb', 'Sunspot_Number',
                                      'Radio_Flux', 'Solar_Wind_Speed', 'X_ray_Flares', 'IMF_Total_Field_Bt',
                                      'IMF_Z_Component_Bz', 'foF2', 'h_F2', 'MUF', 'FOT']}

    return data

def muf_fot_line_chart(muf_values, fot_values, distances):
    
    distance_labels = [str(d) + " km" for d in distances]

    line_chart = (
        Line()
        .add_xaxis(distance_labels)
        .add_yaxis("MUF (MHz)", muf_values, color='red', linestyle_opts=opts.LineStyleOpts(width=2))
        .add_yaxis("FOT (MHz)", fot_values, color='blue', linestyle_opts=opts.LineStyleOpts(width=2))
        .set_global_opts(
            title_opts=opts.TitleOpts(title="FOT and MUF vs Distance"),
            xaxis_opts=opts.AxisOpts(name="Distance (km)", type_="category"),
            yaxis_opts=opts.AxisOpts(name="Frequency (MHz)"),
            legend_opts=opts.LegendOpts(pos_left="right"),
            tooltip_opts=opts.TooltipOpts(trigger="axis"),
        )
    )
    st_echarts(options=line_chart.dump_options(), height="400px")

def plot_speedometer_gauge(value, max_value, label, color_scheme):
    option = {
        "series": [
            {
                "type": "gauge",
                "startAngle": 180,
                "endAngle": 0,
                "min": 0,
                "max": max_value,
                "splitNumber": 5,
                "axisLine": {
                    "lineStyle": {
                        "width": 10,
                        "color": color_scheme
                    }
                },
                "pointer": {"length": "80%", "width": 5},
                "title": {"show": True, "offsetCenter": [0, "20%"], "fontSize": 12},
                "detail": {"valueAnimation": True, "formatter": '{value}', "fontSize": 14},
                "data": [{"value": value, "name": label}]
            }
        ],
        "animationDurationUpdate": 2000,
        "animationEasingUpdate": "cubicOut"
    }
    st_echarts(option, height="400px")

def color_scheme_for_gauge(value, max_value):
    if value is None:
        return [[1, '#eeeeee']]  # Gray for no data
    ratio = value / max_value
    if ratio < 0.2:
        return [[ratio, '#67e0e3'], [1, '#37a2da']]
    elif ratio < 0.8:
        return [[ratio, '#67e0e3'], [1, '#f6c7c7']]
    else:
        return [[ratio, '#67e0e3'], [1, '#fd666d']]

def extract_images_from_pdf(pdf_path, skip_image_indices=None):
    if skip_image_indices is None:
        skip_image_indices = []

    pdf_document = fitz.open(pdf_path)
    images = []
    
    for page_number in range(len(pdf_document)):
        page = pdf_document.load_page(page_number)
        image_list = page.get_images(full=True)
        
        for img_index, img in enumerate(image_list):
            if img_index in skip_image_indices:
                continue  # Skip this image
            
            xref = img[0]
            base_image = pdf_document.extract_image(xref)
            image_bytes = base_image["image"]
            image = Image.open(io.BytesIO(image_bytes))
            images.append(image)
    
    return images


def display_images(images):
    st.subheader("Select and Resize an Image")
    
    # Create a dropdown to select an image
    image_options = [f"Image {i+1}" for i in range(len(images))]
    selected_image_index = st.selectbox("Select an Image", image_options)
    
    # Extract the selected image index
    selected_index = int(selected_image_index.split()[1]) - 1
    
    # Retrieve the selected image
    selected_image = images[selected_index]
    
    # Resize image to fit within 500px width while maintaining aspect ratio
    max_width = 500
    width_percent = (max_width / float(selected_image.size[0]))
    new_height = int((float(selected_image.size[1]) * float(width_percent)))
    resized_image = selected_image.resize((max_width, new_height), Image.ANTIALIAS)
    
    # Display the resized image
    st.image(resized_image, caption=f"Resized Image {selected_index + 1}", use_column_width=True)

def main():
    st.image('welcome_image.png', use_column_width=True)
    # set_png_as_page_bg(['background1.png', 'background2.png', 'background3.png'])

    st.title("Space Weather Parameters Extraction and Visualization")

    # Define the directory where your PDFs are stored
    pdf_directory = r"C:\Users\B-tech\Documents\Python Scripts\PDFs"

    # List PDFs and their dates
    pdf_dates = list_pdfs(pdf_directory)
    

    if pdf_dates:
        # Create a list of dates for date picker
        dates = [date for date, _ in pdf_dates]
        min_date = min(dates)
        max_date = max(dates)
        
        # Create a date picker widget
        selected_date = st.date_input(
            "Select a Date", 
            value=min_date,  # Set default value to the earliest date
            min_value=min_date, 
            max_value=max_date
        )
        
        # Filter PDFs based on selected date
        filtered_pdfs = [pdf for date, pdf in pdf_dates if date == selected_date]
        
        if filtered_pdfs:
            selected_pdf = st.selectbox("Select a PDF", filtered_pdfs)
            pdf_file_path = os.path.join(pdf_directory, selected_pdf)
            
            # Extract text from the selected PDF
            extracted_text = extract_text_from_pdf(pdf_file_path)
            

            # # Display extracted text
            # st.subheader("Extracted Text from PDF")
            # st.text_area("Extracted Text", extracted_text, height=300)
            
            # Parse the text for relevant parameters
            parsed_data = parse_extracted_text(extracted_text)
            # st. subheader('Extracted Parsed Data')
            # st.text_area("Parsed Data", parsed_data, height= 100)

            # Display the parsed data as gauges and charts
        with st.container():
            st.markdown("""
                <div style="display: flex; justify-content: center; align-items: center; height: 100px;">
                    <h3 style="font-size: 30px; margin: 0;">Local Current Ionospheric Conditions (Sonmiani)</h3>
                </div>
                """, unsafe_allow_html=True)

           
            cols = st.columns(3)

            with cols[0]:
               
                if parsed_data['foF2'] is not None:
                    st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Critical Frequency of F2 Layer (foF2):</strong> 
            <small><a href="#" title="The critical frequency of the F2 layer represents the highest frequency at which radio waves can be reflected back to Earth by the F2 layer of the ionosphere. It is a key parameter for assessing ionospheric conditions.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)


                    # Display the gauge visualization with the specified range and colors
                    streamviz.gauge(
                        gTheme='black',
                        gVal=parsed_data['foF2'],
                        gcLow='white',
                        gcMid='rosybrown',
                        gcHigh='darkred',
                        grMid=10,
                        arBot=0,
                        arTop=20,
                        sFix="MHz",
                        gSize='MED'
                    )
                else:
                    st.write("foF2: No data found")


            with cols[1]:
                    if parsed_data['h_F2'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Virtual Height of F2 Layer (h F2):</strong> 
            <small><a href="#" title="The virtual height of the F2 layer is the altitude at which the electron density of the ionosphere would need to be for the F2 layer to reflect radio waves. It gives insight into the ionospheric profile and its variations.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)
                        streamviz.gauge(
                            gVal=parsed_data['h_F2'],gTheme='black', arBot=0, arTop=400,gMode='number',
                            gcLow='blue', gcMid='green', gcHigh='red', grMid=200, gSize='MED',sFix='Km'
                        )
                    else:
                        st.write("h F2: No data found")

            with cols[2]:
                    if parsed_data['TEC'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Total Electron Content (TEC):</strong> 
            <small><a href="#" title="Total Electron Content measures the total number of electrons along the path of a satellite signal through the ionosphere. It is used to assess ionospheric conditions and its impact on satellite communication and GPS systems.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)

                        streamviz.gauge(
                            gVal=parsed_data['TEC'],pTheme='streamlit', gTheme='black',arBot=0, arTop=100, sFix="TEC",
                            gcLow='blue', gcMid='green', gcHigh='red', grMid=50, gSize='MED'
                        )
                    else:
                        st.write("TEC: No data found")
            # Display MUF and FOT values
            
            combined_graph(parsed_data['MUF'], parsed_data['FOT'],parsed_data['Distance'])
            
        with st.container():
            st.markdown("""
                <div style="display: flex; justify-content: center; align-items: center; height: 80px;">
                    <h3 style="font-size: 30px; margin: 0;">Local Geomagnetic Conditions</h3>
                </div>
                """, unsafe_allow_html=True)


            cols2 = st.columns(3)

            with cols2[0]:
                    if parsed_data['K_index'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Kp-index:</strong> 
            <small><a href="#" title="The Kp-index is a scale from 0 to 9 that quantifies the magnitude of geomagnetic activity. It is used to describe the level of disturbances in Earth's magnetic field, typically caused by solar wind and coronal mass ejections.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)
                        streamviz.gauge(
                            gVal=parsed_data['K_index'],gMode='number' ,arBot=0, arTop=10, sFix="Kp-index",
                            gcLow='blue', gcMid='green', gcHigh='red', grMid=5, gSize='MED'
                        )
                    else:
                        st.write("K-index: No data found")

            with cols2[1]:
                    if parsed_data['Total_Field_Son'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Total Field at Sonmiani:</strong> 
            <small><a href="#" title="This refers to the total geomagnetic field strength measured at Sonmiani. It is an important parameter for understanding local geomagnetic conditions and space weather effects in the region.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)

                        streamviz.gauge(
                            gVal=parsed_data['Total_Field_Son'],gMode='number',arBot=0, arTop=100000, sFix="nT",
                            gcLow='blue', gcMid='green', gcHigh='red', grMid=50000, gSize='MED'
                        )
                    else:
                        st.write("Total_Field_Son: No data found")

            with cols2[2]:
                    if parsed_data['Total_Field_Isb'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Total Field at Islamabad:</strong> 
            <small><a href="#" title="This indicates the total geomagnetic field strength measured at Islamabad. It helps in analyzing regional geomagnetic activity and its impact on local space weather conditions.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)

                        streamviz.gauge(
                            gVal=parsed_data['Total_Field_Isb'],gMode='number',arBot=0, arTop=100000, sFix="nT",
                            gcLow='blue', gcMid='green', gcHigh='red', grMid=50000, gSize='MED'
                        )
                    else:
                        st.write("Total_Field_Isb: No data found")

        placeholder = st.empty()

        # Render centered content within the placeholder
        with placeholder.container():
            st.markdown("""
                <div style="display: flex; justify-content: center; align-items: center; height: 100px;">
                    <h2 style="font-size: 36px; margin: 0;">Latest Solar Conditions</h2>
                </div>
                """, unsafe_allow_html=True)


            cols3 = st.columns(3)

            with cols3[0]:
                    if parsed_data['Sunspot_Number'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Sunspot Number:</strong> 
            <small><a href="#" title="The sunspot number represents the count of sunspots visible on the solar surface. Sunspots are associated with solar activity and can influence space weather by affecting solar radiation and solar wind.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)

                        streamviz.gauge(
                            gVal=parsed_data['Sunspot_Number'], arBot=0, arTop=1000, gTitle="Sunspots", gMode='number',
                            gcLow='blue', gcMid='green', gcHigh='red', grMid=250, gSize='LRG'
                        )
                    else:
                        st.write("Sunspot Number: No data found")

            with cols3[1]:
                    if parsed_data['Radio_Flux'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Radio Flux:</strong> 
            <small><a href="#" title="Radio flux is the measurement of solar radio emissions, specifically at 10.7 cm wavelength, which provides an indicator of solar activity and its impact on space weather.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)

                        streamviz.gauge(
                            gVal=parsed_data['Radio_Flux'],arBot=0, arTop=300, sFix="SFU",
                            gcLow='blue', gcMid='green', gcHigh='red', grMid=150, gSize='LRG'
                        )
                    else:
                        st.write("Radio Flux: No data found")

            with cols3[2]:
                    if parsed_data['Solar_Wind_Speed'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>Solar Wind Speed:</strong> 
            <small><a href="#" title="Solar wind speed measures the velocity of the solar wind as it travels through space. Variations in solar wind speed can affect Earth's magnetosphere and space weather conditions.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)

                        streamviz.gauge(
                            gVal=parsed_data['Solar_Wind_Speed'], arBot=0, arTop=1000, sFix="Km/s",
                            gcLow='Green', gcMid='orange', gcHigh='red', grMid=500, gSize='LRG'
                        )
                    else:
                        st.write("Solar Wind Speed: No data found")

        

            cols4 = st.columns(3)

            with cols4[1]:
                    if parsed_data['IMF_Total_Field_Bt'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>IMF Total Field (Bt):</strong> 
            <small><a href="#" title="The Interplanetary Magnetic Field (IMF) Total Field (Bt) measures the strength of the magnetic field carried by the solar wind. It is crucial for understanding interactions between the solar wind and Earth's magnetosphere.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)

                        streamviz.gauge(
                            gVal=-parsed_data['IMF_Total_Field_Bt'], arTop=-30, sFix="nT",
                            gcLow='blue', gcMid='green', gcHigh='red',grLow=-30 , grMid=-15, gSize='MED'
                        )
                    else:
                        st.write("IMF Total Field Bt: No data found")

            with cols4[0]:
                    if parsed_data['IMF_Z_Component_Bz'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>IMF Z Component Bz:</strong> 
            <small><a href="#" title="The IMF Z Component (Bz) represents the magnetic field component of the solar wind along the solar-rotational axis. It is important for analyzing geomagnetic activity and space weather effects.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)

                        streamviz.gauge(
                            gVal=parsed_data['IMF_Z_Component_Bz'],arBot=0, arTop=30, sFix="nT",
                            gcLow='blue', gcMid='green', gcHigh='red', grMid=15, gSize='MED'
                        )
                    else:
                        st.write("IMF Z Component Bz: No data found")

            with cols4[2]:
                    if parsed_data['X_ray_Flares'] is not None:
                        st.markdown("""
    <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
        <div>
            <strong>X-ray Flares:</strong> 
            <small><a href="#" title="X-ray flare classification categorizes solar flares by their intensity. A-Class flares are small with minimal impact, while B-Class flares are moderate with minor effects. C-Class flares are stronger and can affect radio communications. M-Class flares are major, causing significant disruptions to satellites and power grids. X-Class flares are the most intense, leading to major technology and power system disruptions. Each class has a numeric scale to indicate intensity, helping predict and manage solar flare effects on Earth.">[?]</a></small>
        </div>
    </div>
    """, unsafe_allow_html=True)


                        # Extract the class and numeric part
                        flare_class = parsed_data['X_ray_Flares'][0]  # e.g., 'B'
                        flare_value = float(parsed_data['X_ray_Flares'][1:])  # e.g., '4.0'

                        # Center align both horizontally and vertically and make the text bigger
                        st.markdown(f"""
                        <div style="display: flex; justify-content: center; align-items: center; height: 200px;">
                            <div style="text-align: center; font-size: 24px;">
                                <div>Flare Class: <strong>{flare_class}</strong></div>
                                <div>Flare Intensity: <strong>{flare_value}</strong></div>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

                      

            # Image extraction and display
            # st.subheader("Extracted Images from PDF")
            st.markdown("""
        <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
            <h2 style="font-size: 32px; margin: 0;">Current Solar Images</h2>
        </div>
        """, unsafe_allow_html=True)

            images = extract_images_from_pdf(pdf_file_path)
            
            # Display images side by side
            if len(images) >= 3:
               
                col1, col2 = st.columns(2)
                
                # Display Image 2
                with col1:
                    image_2 = images[1]  # Image 2 (index 1)
                    if image_2:
                        st.image(image_2, caption="Image 2", use_column_width=True)

                # Display Image 3
                with col2:
                    image_3 = images[2]  # Image 3 (index 2)
                    if image_3:
                        st.image(image_3, caption="Image 3", use_column_width=True)

            elif len(images) == 2:
                st.subheader("Image 2")
                st.image(images[1], caption="Image 2", use_column_width=True)

            elif len(images) == 1:
                st.subheader("Image 1")
                st.image(images[0], caption="Image 1", use_column_width=True)

        discussion_text = extract_discussion_section(extracted_text)
        st.markdown("""
        <div style="display: flex; justify-content: center; align-items: center; text-align: center;">
            <h2 style="font-size: 32px; margin: 0;">Discussion:</h2>
        </div>
        """, unsafe_allow_html=True)

        st.write(discussion_text)

if __name__ == "__main__":
    main()
    