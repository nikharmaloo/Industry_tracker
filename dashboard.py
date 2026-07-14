import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go
from kiteconnect import KiteConnect
import re
import warnings
warnings.filterwarnings('ignore')

# ============================================
# PAGE CONFIG
# ============================================
st.set_page_config(
    page_title="Industry Movement Tracker",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("📊 Indian Stock Market Industry Tracker")

# ============================================
# SESSION STATE INITIALIZATION
# ============================================
if 'df_with_symbols' not in st.session_state:
    st.session_state.df_with_symbols = None
if 'price_df' not in st.session_state:
    st.session_state.price_df = None
if 'index_values_mcap' not in st.session_state:
    st.session_state.index_values_mcap = None
if 'index_values_equal' not in st.session_state:
    st.session_state.index_values_equal = None
if 'data_date' not in st.session_state:
    st.session_state.data_date = None
if 'api_key' not in st.session_state:
    st.session_state.api_key = ""
if 'access_token' not in st.session_state:
    st.session_state.access_token = ""
if 'api_secret' not in st.session_state:
    st.session_state.api_secret = ""
if 'uploaded_file_name' not in st.session_state:
    st.session_state.uploaded_file_name = None
if 'kite_connected' not in st.session_state:
    st.session_state.kite_connected = False
if 'all_instruments' not in st.session_state:
    st.session_state.all_instruments = None

# ============================================
# SIDEBAR - CONFIGURATION
# ============================================
st.sidebar.header("🔧 Configuration")

# File upload
uploaded_file = st.sidebar.file_uploader(
    "Upload Screener Excel File",
    type=['xlsx'],
    help="Upload the file from Google Colab"
)

if uploaded_file:
    st.session_state.uploaded_file_name = uploaded_file.name

# Kite Connect Settings
st.sidebar.subheader("Kite Connect API")

api_key = st.sidebar.text_input(
    "API Key",
    value=st.session_state.api_key if st.session_state.api_key else "p8p86ywprkvkov7a",
    help="Get from https://developers.kite.trade/"
)
st.session_state.api_key = api_key

api_secret = st.sidebar.text_input(
    "API Secret",
    value=st.session_state.api_secret if st.session_state.api_secret else "",
    type="password",
    help="Get from your Kite app settings"
)
st.session_state.api_secret = api_secret

access_token = st.sidebar.text_input(
    "Access Token",
    value=st.session_state.access_token if st.session_state.access_token else "",
    type="password",
    help="Generate from Kite Connect"
)
st.session_state.access_token = access_token

# Token generation helper
st.sidebar.subheader("🔄 Generate Access Token")
st.sidebar.markdown(f"""
1. Visit: [https://kite.trade/connect/login?api_key={api_key}](https://kite.trade/connect/login?api_key={api_key})
2. Login with Zerodha credentials
3. Copy the `request_token` from the redirect URL
4. Paste it below and click Generate
""")

request_token = st.sidebar.text_input(
    "Request Token",
    type="password",
    help="Copy from the redirect URL after login"
)

if st.sidebar.button("🔄 Generate Access Token") and request_token and api_secret:
    try:
        kite_temp = KiteConnect(api_key=api_key)
        data = kite_temp.generate_session(request_token, api_secret)
        new_token = data["access_token"]
        st.session_state.access_token = new_token
        st.sidebar.success(f"✅ Token generated and saved!")
        st.sidebar.code(new_token, language="text")
        st.sidebar.info("Token has been saved. Click 'Fetch Data' to continue.")
        st.rerun()
    except Exception as e:
        st.sidebar.error(f"❌ Error: {str(e)}")

# Date Range
st.sidebar.subheader("Analysis Period")
col1, col2 = st.sidebar.columns(2)
with col1:
    start_date = st.date_input(
        "From",
        datetime.now() - timedelta(days=180)
    )
with col2:
    end_date = st.date_input(
        "To",
        datetime.now()
    )

# ============================================
# HELPER FUNCTIONS
# ============================================
def safe_float(val):
    if pd.isna(val) or val is None or val == '' or val == 'N/A':
        return None
    try:
        return float(val)
    except:
        return None

def safe_format_percent(val):
    if pd.isna(val) or val is None or val == '' or val == 'N/A':
        return 'N/A'
    try:
        return f"{float(val):.2f}%"
    except:
        return str(val)

def color_negative_red_safe(val):
    if pd.isna(val) or val is None or val == '' or val == 'N/A':
        return ''
    try:
        num = float(val)
        return 'color: red; font-weight: bold' if num < 0 else 'color: green; font-weight: bold'
    except:
        return ''

def parse_market_cap_safe(mcap_str):
    if pd.isna(mcap_str) or mcap_str == '' or mcap_str is None:
        return None
    try:
        mcap_str = str(mcap_str)
        mcap_str = re.sub(r'[₹,\s]', '', mcap_str)
        mcap_str = re.sub(r'Cr$', '', mcap_str)
        nums = re.findall(r'[\d.]+', mcap_str)
        if nums:
            return float(nums[0])
        return None
    except:
        return None

def calc_performance_safe(series, days):
    if series is None or len(series) < days:
        return None
    try:
        return ((series.iloc[-1] / series.iloc[-days-1]) - 1) * 100
    except:
        return None

def get_stock_performance_safe(symbol, price_df):
    if symbol not in price_df.columns:
        return None
    
    try:
        series = price_df[symbol].dropna()
        if len(series) < 2:
            return None
        
        def calc_ret(days):
            if len(series) < days + 1:
                return None
            try:
                return ((series.iloc[-1] / series.iloc[-days-1]) - 1) * 100
            except:
                return None
        
        return {
            '1D': calc_ret(1),
            '5D': calc_ret(5),
            '1M': calc_ret(21),
            '3M': calc_ret(63),
            '6M': calc_ret(126)
        }
    except:
        return None

def create_styled_dataframe(df, format_cols=None):
    if df is None or len(df) == 0:
        return None
    
    df_display = df.copy()
    
    for col in df_display.columns:
        if col != 'Company' and col != 'Symbol':
            df_display[col] = df_display[col].apply(safe_float)
    
    styled = df_display.style.applymap(color_negative_red_safe)
    
    for col in df_display.columns:
        if col != 'Company' and col != 'Symbol':
            styled = styled.format({col: safe_format_percent}, na_rep='N/A')
    
    return styled

def get_all_instruments(kite):
    """Get all instruments and cache them - includes both NSE and BSE"""
    if st.session_state.all_instruments is None:
        with st.spinner("Loading all instruments from Kite..."):
            instruments = []
            # Get NSE instruments
            try:
                nse_inst = kite.instruments("NSE")
                instruments.extend(nse_inst)
                st.info(f"✅ Loaded {len(nse_inst)} NSE instruments")
            except Exception as e:
                st.warning(f"⚠️ Could not load NSE instruments: {str(e)}")
            
            # Get BSE instruments
            try:
                bse_inst = kite.instruments("BSE")
                instruments.extend(bse_inst)
                st.info(f"✅ Loaded {len(bse_inst)} BSE instruments")
            except Exception as e:
                st.warning(f"⚠️ Could not load BSE instruments: {str(e)}")
            
            st.session_state.all_instruments = pd.DataFrame(instruments)
    return st.session_state.all_instruments

def map_symbols_to_tokens(df_with_symbols, inst_df):
    """Map symbols to tokens using multiple strategies - supports both NSE and BSE"""
    symbol_to_token = {}
    symbol_to_exchange = {}
    
    # Create lookup dictionaries for faster searching
    nse_lookup = {}
    bse_lookup = {}
    
    for _, row in inst_df.iterrows():
        exchange = row.get('exchange', '')
        tradingsymbol = row.get('tradingsymbol', '')
        token = row.get('instrument_token', '')
        
        if exchange == 'NSE':
            nse_lookup[tradingsymbol] = token
        elif exchange == 'BSE':
            bse_lookup[tradingsymbol] = token
    
    for _, row in df_with_symbols.iterrows():
        symbol = row['NSE']
        if pd.isna(symbol) or symbol == '':
            continue
        
        # Clean symbol
        clean_symbol = str(symbol).strip()
        
        # Strategy 1: Direct NSE match
        if clean_symbol in nse_lookup:
            symbol_to_token[clean_symbol] = nse_lookup[clean_symbol]
            symbol_to_exchange[clean_symbol] = 'NSE'
            continue
        
        # Strategy 2: Direct BSE match
        if clean_symbol in bse_lookup:
            symbol_to_token[clean_symbol] = bse_lookup[clean_symbol]
            symbol_to_exchange[clean_symbol] = 'BSE'
            continue
        
        # Strategy 3: Try with suffix variations
        variants = [
            clean_symbol,
            f"{clean_symbol}-EQ",
            f"{clean_symbol}EQ",
            clean_symbol.replace('-', ''),
            clean_symbol.replace('&', 'AND'),
            clean_symbol.replace('.', ''),
        ]
        
        for variant in variants:
            if variant in nse_lookup:
                symbol_to_token[clean_symbol] = nse_lookup[variant]
                symbol_to_exchange[clean_symbol] = 'NSE'
                break
            if variant in bse_lookup:
                symbol_to_token[clean_symbol] = bse_lookup[variant]
                symbol_to_exchange[clean_symbol] = 'BSE'
                break
        
        # Strategy 4: Try BSE numbers as string
        if clean_symbol not in symbol_to_token and clean_symbol.isdigit():
            bse_match = inst_df[inst_df['tradingsymbol'] == clean_symbol]
            if not bse_match.empty:
                symbol_to_token[clean_symbol] = bse_match.iloc[0]['instrument_token']
                symbol_to_exchange[clean_symbol] = 'BSE'
    
    # Store exchange info in session state for reference
    st.session_state.symbol_exchange = symbol_to_exchange
    
    return symbol_to_token

# ============================================
# MAIN CONTENT
# ============================================
if not uploaded_file:
    st.info("👈 Please upload your Excel file to start")
    st.markdown("""
    ### How to use this dashboard:
    1. **Get your data**: Use the symbol extractor script to get symbols
    2. **Upload here**: Upload the Excel file with all symbols
    3. **Connect Kite**: Enter your Kite Connect credentials
    4. **Analyze**: View industry movements and trends
    """)
    
elif not api_key:
    st.warning("⚠️ Please enter your API Key in the sidebar")
    
elif not access_token:
    st.warning("⚠️ Please enter your Access Token")
    
else:
    try:
        # Load data
        if st.session_state.df_with_symbols is None or st.session_state.uploaded_file_name != uploaded_file.name:
            df = pd.read_excel(uploaded_file)
            df.columns = df.columns.str.strip()
            
            # Check for NSE_Extracted column (from the symbol extraction script)
            if 'NSE_Extracted' in df.columns:
                # Use extracted symbols
                df['NSE'] = df['NSE_Extracted'].fillna(df['NSE'])
            
            # Filter companies with symbols
            df_with_symbols = df[df['NSE'] != ''].copy()
            df_with_symbols = df_with_symbols[df_with_symbols['NSE'].notna()]
            
            st.session_state.df_with_symbols = df_with_symbols
            st.success(f"✅ Loaded {len(df_with_symbols)} companies with symbols")
        
        df_with_symbols = st.session_state.df_with_symbols
        
        # Initialize Kite
        kite = KiteConnect(api_key=api_key)
        kite.set_access_token(access_token)
        
        try:
            user = kite.profile()
            st.sidebar.success(f"✅ Connected as {user['user_name']}")
            st.session_state.kite_connected = True
        except Exception as e:
            st.sidebar.error(f"❌ Connection failed: {str(e)}")
            st.session_state.kite_connected = False
        
        if st.session_state.kite_connected:
            col_refresh1, col_refresh2, col_refresh3 = st.columns([1, 1, 2])
            with col_refresh1:
                if st.button("🔄 Refresh Market Cap Data", type="primary"):
                    st.session_state.index_values_mcap = None
                    st.rerun()
            with col_refresh2:
                if st.button("🔄 Refresh Equal Weight Data", type="primary"):
                    st.session_state.index_values_equal = None
                    st.rerun()
            with col_refresh3:
                if st.session_state.data_date:
                    st.info(f"📊 Data loaded on: {st.session_state.data_date}")
            
            # Get all instruments (NSE + BSE)
            inst_df = get_all_instruments(kite)
            
            # Fetch Market Cap Weighted data
            if st.session_state.index_values_mcap is None:
                with st.spinner("Fetching Market Cap Weighted data from Kite (NSE + BSE)..."):
                    
                    # Map symbols using multiple strategies (supports both NSE and BSE)
                    symbol_to_token = map_symbols_to_tokens(df_with_symbols, inst_df)
                    
                    st.info(f"✅ Mapped {len(symbol_to_token)} symbols to instruments (NSE + BSE)")
                    
                    # Show breakdown of NSE vs BSE
                    if 'symbol_exchange' in st.session_state:
                        exchanges = st.session_state.symbol_exchange
                        nse_count = sum(1 for v in exchanges.values() if v == 'NSE')
                        bse_count = sum(1 for v in exchanges.values() if v == 'BSE')
                        st.info(f"📊 {nse_count} from NSE, {bse_count} from BSE")
                    
                    # Fetch historical data
                    from_date_str = start_date.strftime('%Y-%m-%d')
                    to_date_str = end_date.strftime('%Y-%m-%d')
                    
                    price_data = {}
                    
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    symbols_list = list(symbol_to_token.keys())
                    
                    if len(symbols_list) > 0:
                        for idx, symbol in enumerate(symbols_list):
                            try:
                                token = symbol_to_token[symbol]
                                data = kite.historical_data(
                                    token,
                                    from_date_str,
                                    to_date_str,
                                    interval='day'
                                )
                                
                                if data and len(data) > 0:
                                    df_price = pd.DataFrame(data)
                                    df_price['date'] = pd.to_datetime(df_price['date'])
                                    df_price.set_index('date', inplace=True)
                                    price_data[symbol] = df_price['close']
                                
                            except Exception as e:
                                pass
                            
                            progress_bar.progress((idx + 1) / len(symbols_list))
                            status_text.text(f"Fetching: {symbol} ({idx+1}/{len(symbols_list)})")
                        
                        progress_bar.empty()
                        status_text.empty()
                        
                        if price_data:
                            price_df = pd.DataFrame(price_data)
                            st.session_state.price_df = price_df
                            
                            # Calculate Market Cap Weighted indices
                            industries = df_with_symbols['Industry'].unique()
                            index_values_mcap = pd.DataFrame(index=price_df.index)
                            
                            for industry in industries:
                                industry_stocks = df_with_symbols[
                                    df_with_symbols['Industry'] == industry
                                ]
                                
                                available = [
                                    s for s in industry_stocks['NSE']
                                    if s in price_df.columns and s != ''
                                ]
                                
                                if len(available) == 0:
                                    continue
                                
                                # Parse market caps safely
                                weights = {}
                                for _, row in industry_stocks.iterrows():
                                    symbol = row['NSE']
                                    if symbol in available and symbol and symbol != '':
                                        mcap_val = parse_market_cap_safe(row.get('Market_Cap', None))
                                        if mcap_val and mcap_val > 0:
                                            weights[symbol] = mcap_val
                                
                                if weights:
                                    total = sum(weights.values())
                                    if total > 0:
                                        weights = {k: v/total for k, v in weights.items()}
                                    else:
                                        weights = {s: 1/len(available) for s in available}
                                else:
                                    weights = {s: 1/len(available) for s in available}
                                
                                # Calculate returns
                                returns = price_df[available].pct_change().fillna(0)
                                
                                # Calculate weighted return
                                weighted_ret = pd.Series(0, index=returns.index)
                                for symbol, weight in weights.items():
                                    if symbol in returns.columns:
                                        weighted_ret += returns[symbol] * weight
                                
                                index_values_mcap[industry] = (1 + weighted_ret).cumprod() * 1000
                            
                            st.session_state.index_values_mcap = index_values_mcap
                            st.session_state.data_date = datetime.now().strftime('%Y-%m-%d %H:%M')
                            
                            st.success(f"✅ Market Cap Weighted indices calculated for {len(index_values_mcap.columns)} industries")
                        else:
                            st.error("❌ No price data retrieved")
                    else:
                        st.error("❌ No symbols mapped to instruments")
            
            # Fetch Equal Weighted data
            if st.session_state.index_values_equal is None and st.session_state.price_df is not None:
                with st.spinner("Calculating Equal Weighted indices..."):
                    
                    price_df = st.session_state.price_df
                    
                    # Calculate Equal Weighted indices
                    industries = df_with_symbols['Industry'].unique()
                    index_values_equal = pd.DataFrame(index=price_df.index)
                    
                    for industry in industries:
                        industry_stocks = df_with_symbols[
                            df_with_symbols['Industry'] == industry
                        ]
                        
                        available = [
                            s for s in industry_stocks['NSE']
                            if s in price_df.columns and s != ''
                        ]
                        
                        if len(available) == 0:
                            continue
                        
                        returns = price_df[available].pct_change().fillna(0)
                        avg_return = returns.mean(axis=1)
                        index_values_equal[industry] = (1 + avg_return).cumprod() * 1000
                    
                    st.session_state.index_values_equal = index_values_equal
                    st.success(f"✅ Equal Weighted indices calculated for {len(index_values_equal.columns)} industries")
            
            # ============================================
            # DISPLAY RESULTS
            # ============================================
            if st.session_state.index_values_mcap is not None or st.session_state.index_values_equal is not None:
                
                # Create tabs
                tab_mcap, tab_equal = st.tabs([
                    "📊 Market Cap Weighted",
                    "⚖️ Equal Weighted"
                ])
                
                def display_performance(index_values, title):
                    """Display performance for a given index"""
                    
                    if index_values is None or len(index_values) == 0:
                        st.warning("No data available")
                        return
                    
                    # Calculate performance matrix
                    performance = pd.DataFrame(index=index_values.columns)
                    performance['1D'] = index_values.apply(lambda x: calc_performance_safe(x, 1))
                    performance['5D'] = index_values.apply(lambda x: calc_performance_safe(x, 5))
                    performance['1M'] = index_values.apply(lambda x: calc_performance_safe(x, 21))
                    performance['3M'] = index_values.apply(lambda x: calc_performance_safe(x, 63))
                    performance['6M'] = index_values.apply(lambda x: calc_performance_safe(x, 126))
                    
                    # Convert to numeric
                    for col in performance.columns:
                        performance[col] = pd.to_numeric(performance[col], errors='coerce')
                    
                    # Remove any rows with all NaN
                    performance = performance.dropna(how='all')
                    
                    if len(performance) == 0:
                        st.warning("No performance data available")
                        return
                    
                    st.subheader(f"{title} - Industry Performance Overview")
                    st.write("💡 **Select an industry from the dropdown below to see detailed stock performance**")
                    
                    # Display performance table
                    display_df = performance.copy()
                    styled = display_df.style.applymap(color_negative_red_safe)
                    for col in display_df.columns:
                        styled = styled.format({col: safe_format_percent}, na_rep='N/A')
                    st.dataframe(styled, use_container_width=True, height=400)
                    
                    # Industry selection dropdown
                    st.subheader("📈 Drill Down into Industry")
                    selected_industry = st.selectbox(
                        "Select an industry to see its constituent stocks",
                        performance.index.tolist(),
                        key=f"drilldown_{title}"
                    )
                    
                    if selected_industry:
                        st.subheader(f"📊 {selected_industry} - Constituent Stocks Performance")
                        
                        # Get stocks in this industry
                        industry_stocks = st.session_state.df_with_symbols[
                            st.session_state.df_with_symbols['Industry'] == selected_industry
                        ]
                        
                        # Get available stocks with price data
                        available_stocks = [
                            s for s in industry_stocks['NSE']
                            if s in st.session_state.price_df.columns and s != ''
                        ]
                        
                        if available_stocks:
                            stock_perf_data = []
                            for symbol in available_stocks:
                                perf = get_stock_performance_safe(symbol, st.session_state.price_df)
                                if perf:
                                    company_name = industry_stocks[
                                        industry_stocks['NSE'] == symbol
                                    ]['Company_Name'].iloc[0] if len(industry_stocks) > 0 else symbol
                                    stock_perf_data.append({
                                        'Symbol': symbol,
                                        'Company': company_name,
                                        '1D': perf['1D'],
                                        '5D': perf['5D'],
                                        '1M': perf['1M'],
                                        '3M': perf['3M'],
                                        '6M': perf['6M']
                                    })
                            
                            if stock_perf_data:
                                stock_df = pd.DataFrame(stock_perf_data)
                                stock_df.set_index('Symbol', inplace=True)
                                
                                styled_stock = create_styled_dataframe(stock_df)
                                if styled_stock is not None:
                                    st.dataframe(styled_stock, use_container_width=True, height=400)
                                
                                # Top and bottom performers
                                col1, col2 = st.columns(2)
                                with col1:
                                    st.subheader(f"🟢 Top 5 Stocks (6M) in {selected_industry}")
                                    try:
                                        stock_6m = stock_df['6M'].apply(safe_float).dropna()
                                        if len(stock_6m) > 0:
                                            top_stocks = stock_6m.nlargest(min(5, len(stock_6m)))
                                            top_df = pd.DataFrame({
                                                'Company': [stock_df.loc[idx, 'Company'] for idx in top_stocks.index],
                                                '6M': top_stocks.values
                                            })
                                            if not top_df.empty:
                                                top_styled = top_df.style.format({'6M': safe_format_percent})
                                                st.dataframe(top_styled)
                                    except Exception as e:
                                        st.info("No data available")
                                
                                with col2:
                                    st.subheader(f"🔴 Bottom 5 Stocks (6M) in {selected_industry}")
                                    try:
                                        stock_6m = stock_df['6M'].apply(safe_float).dropna()
                                        if len(stock_6m) > 0:
                                            bottom_stocks = stock_6m.nsmallest(min(5, len(stock_6m)))
                                            bottom_df = pd.DataFrame({
                                                'Company': [stock_df.loc[idx, 'Company'] for idx in bottom_stocks.index],
                                                '6M': bottom_stocks.values
                                            })
                                            if not bottom_df.empty:
                                                bottom_styled = bottom_df.style.format({'6M': safe_format_percent})
                                                st.dataframe(bottom_styled)
                                    except Exception as e:
                                        st.info("No data available")
                            else:
                                st.info("No stock performance data available")
                        else:
                            st.info("No stocks with price data available for this industry")
                    
                    # Top/Bottom performers
                    st.subheader("🏆 Top Performers vs Bottom Performers")
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.markdown("### 🟢 Top 10 (6 Month)")
                        perf_6m = performance['6M'].dropna()
                        if not perf_6m.empty:
                            try:
                                top10 = perf_6m.nlargest(min(10, len(perf_6m)))
                                top10_df = pd.DataFrame(top10, columns=['Return %'])
                                top10_styled = top10_df.style.format({'Return %': safe_format_percent})
                                st.dataframe(top10_styled, use_container_width=True)
                            except:
                                st.info("Error displaying top performers")
                        else:
                            st.info("No data available")
                    
                    with col2:
                        st.markdown("### 🔴 Bottom 10 (6 Month)")
                        perf_6m = performance['6M'].dropna()
                        if not perf_6m.empty:
                            try:
                                bottom10 = perf_6m.nsmallest(min(10, len(perf_6m)))
                                bottom10_df = pd.DataFrame(bottom10, columns=['Return %'])
                                bottom10_styled = bottom10_df.style.format({'Return %': safe_format_percent})
                                st.dataframe(bottom10_styled, use_container_width=True)
                            except:
                                st.info("Error displaying bottom performers")
                        else:
                            st.info("No data available")
                    
                    # Heatmap
                    st.subheader("🔥 Industry Performance Heatmap")
                    
                    perf_clean = performance.copy()
                    for col in perf_clean.columns:
                        perf_clean[col] = pd.to_numeric(perf_clean[col], errors='coerce')
                    
                    if '6M' in perf_clean.columns:
                        perf_clean = perf_clean.sort_values('6M', ascending=False)
                    
                    if len(perf_clean) > 0:
                        try:
                            fig = px.imshow(
                                perf_clean,
                                labels=dict(x="Time Period", y="Industry", color="Return %"),
                                x=['1D', '5D', '1M', '3M', '6M'],
                                color_continuous_scale='RdYlGn',
                                aspect='auto',
                                height=max(400, len(perf_clean) * 20),
                                text_auto='.1f',
                                title=f"{title} - Industry Returns Heatmap"
                            )
                            
                            fig.update_layout(
                                xaxis_title="Time Period",
                                yaxis_title="Industry",
                                font=dict(size=12),
                                title_font=dict(size=16),
                                coloraxis_colorbar=dict(title="Return %", tickformat=".1f"),
                                xaxis=dict(tickangle=0),
                                yaxis=dict(tickfont=dict(size=10))
                            )
                            
                            fig.update_traces(
                                hovertemplate="<b>%{y}</b><br>Period: %{x}<br>Return: %{z:.2f}%<extra></extra>"
                            )
                            
                            st.plotly_chart(fig, use_container_width=True)
                        except Exception as e:
                            st.warning(f"Could not display heatmap: {str(e)}")
                    else:
                        st.info("No data available for heatmap")
                    
                    # Individual Industry view
                    st.subheader("📊 Individual Industry Analysis")
                    selected = st.selectbox(
                        "Select Industry to analyze",
                        index_values.columns.tolist(),
                        key=f"select_{title}"
                    )
                    
                    if selected and index_values is not None:
                        col1, col2 = st.columns([2, 1])
                        
                        with col1:
                            try:
                                fig = go.Figure()
                                fig.add_trace(go.Scatter(
                                    x=index_values.index,
                                    y=index_values[selected],
                                    mode='lines',
                                    name=selected,
                                    line=dict(width=2, color='blue'),
                                    fill='tozeroy',
                                    fillcolor='rgba(0,0,255,0.1)'
                                ))
                                fig.update_layout(
                                    title=f"{selected} - Index Value (Base: 1000)",
                                    xaxis_title="Date",
                                    yaxis_title="Index Value",
                                    height=500,
                                    hovermode='x unified'
                                )
                                st.plotly_chart(fig, use_container_width=True)
                            except:
                                st.warning("Could not display chart")
                        
                        with col2:
                            st.subheader("📊 Returns Summary")
                            if selected in performance.index:
                                perf_row = performance.loc[selected]
                                
                                metrics = [
                                    ('1 Day', perf_row['1D']),
                                    ('5 Days', perf_row['5D']),
                                    ('1 Month', perf_row['1M']),
                                    ('3 Months', perf_row['3M']),
                                    ('6 Months', perf_row['6M'])
                                ]
                                
                                for period, ret in metrics:
                                    if not pd.isna(ret) and ret is not None:
                                        try:
                                            st.metric(period, safe_format_percent(ret))
                                        except:
                                            st.metric(period, "N/A")
                                    else:
                                        st.metric(period, "N/A")
                            
                            st.subheader("📋 Constituent Stocks")
                            industry_stocks = st.session_state.df_with_symbols[
                                st.session_state.df_with_symbols['Industry'] == selected
                            ]
                            st.write(f"**Total:** {len(industry_stocks)} stocks")
                            
                            available_stocks = [
                                s for s in industry_stocks['NSE']
                                if s in st.session_state.price_df.columns and s != ''
                            ]
                            
                            if available_stocks:
                                stock_summary = []
                                for symbol in available_stocks[:10]:
                                    perf = get_stock_performance_safe(symbol, st.session_state.price_df)
                                    if perf:
                                        company = industry_stocks[
                                            industry_stocks['NSE'] == symbol
                                        ]['Company_Name'].iloc[0] if len(industry_stocks) > 0 else symbol
                                        stock_summary.append({
                                            'Symbol': symbol,
                                            'Company': company[:30] + '...' if len(company) > 30 else company,
                                            '6M Return': safe_format_percent(perf['6M']) if perf['6M'] is not None else 'N/A'
                                        })
                                
                                if stock_summary:
                                    summary_df = pd.DataFrame(stock_summary)
                                    st.dataframe(summary_df, hide_index=True, use_container_width=True)
                                    if len(available_stocks) > 10:
                                        st.info(f"... and {len(available_stocks) - 10} more stocks")
                            else:
                                st.info("No price data available")
                
                # Display tabs
                with tab_mcap:
                    display_performance(st.session_state.index_values_mcap, "Market Cap Weighted")
                
                with tab_equal:
                    display_performance(st.session_state.index_values_equal, "Equal Weighted")
    
    except Exception as e:
        st.error(f"❌ Error: {str(e)}")
        import traceback
        with st.expander("Show error details"):
            st.code(traceback.format_exc())
        
        st.info("""
        ### Common Issues and Fixes:
        
        1. **Invalid Access Token**: Use the "Generate Access Token" tool in the sidebar
        2. **API Key**: Should be `p8p86ywprkvkov7a`
        3. **Data Issues**: Make sure your Excel file has the correct columns
        4. **Refresh**: Click the refresh buttons to reload data
        
        ### Symbol Mapping:
        - **NSE Symbols**: Direct match from NSE
        - **BSE Symbols**: Matched from BSE exchange
        - **Fallback**: Various symbol format variations are tried
        """)