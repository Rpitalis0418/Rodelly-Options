import streamlit as st
import yfinance as yf
import pandas as pd

# ==========================================
# HELPER FUNCTIONS
# ==========================================

def check_password():
    """Returns `True` if the user had the correct password."""
    def password_entered():
        if st.session_state["password"] == "buying options bad":
            st.session_state["authenticated"] = True
            del st.session_state["password"]
        else:
            st.session_state["authenticated"] = False

    if "authenticated" not in st.session_state:
        st.text_input("Enter password to access the scanner:", type="password", on_change=password_entered, key="password")
        return False
    elif not st.session_state["authenticated"]:
        st.text_input("Enter password to access the scanner:", type="password", on_change=password_entered, key="password")
        st.error("Access Denied. Incorrect password.")
        return False
    else:
        return True

@st.cache_data(ttl=86400) # Cache the list for 24 hours
def get_largecap_tickers():
    """Automatically fetches both the S&P 500 and Nasdaq-100 tickers and combines them."""
    tickers = set()
    
    # 1. Fetch S&P 500
    try:
        url_sp = 'https://en.wikipedia.org/wiki/List_of_S%26P_500_companies'
        table_sp = pd.read_html(url_sp)[0]
        sp500_tickers = table_sp['Symbol'].astype(str).tolist()
        tickers.update(sp500_tickers)
    except Exception:
        # Fallback list if the fetch fails
        tickers.update(["F", "SOFI", "CCL", "PFE", "SNAP", "UBER", "PLTR", "AAPL", "BAC", "T"])
        
    # 2. Fetch Nasdaq-100
    try:
        url_ndx = 'https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies'
        # The Nasdaq-100 table uses 'Ticker' as the column name
        table_ndx = pd.read_html(url_ndx, match='Ticker')[0]
        ndx_tickers = table_ndx['Ticker'].astype(str).tolist()
        tickers.update(ndx_tickers)
    except Exception:
        pass
        
    # Convert the merged set back into a list and return it
    return list(tickers)

@st.cache_data(ttl=86400)
def get_smallcap_tickers():
    """Automatically fetches the S&P 600 SmallCap tickers from Wikipedia."""
    try:
        url = 'https://en.wikipedia.org/wiki/List_of_S%26P_600_companies'
        table = pd.read_html(url)[0]
        return table['Symbol'].astype(str).tolist()
    except Exception:
        return ["KOSS", "BARK", "OUST", "LAZR", "WISH", "CLOV", "MVIS", "GOEV"]

def scan_stocks_for_calls(tickers, min_price, max_price, progress_bar, status_text, is_microcap=False, min_cap=0, max_cap=0):
    """
    Scans tickers, filters by price (and market cap if microcap), 
    and sorts the results by the highest Call Volume to find the "best" options.
    """
    valid_stocks = []
    total_tickers = len(tickers)
    
    for i, ticker_symbol in enumerate(tickers):
        # Clean up ticker formatting (e.g., BRK.B -> BRK-B for Yahoo Finance)
        ticker_symbol = ticker_symbol.replace('.', '-')
        
        # Update Streamlit UI
        progress_bar.progress((i + 1) / total_tickers)
        status_text.text(f"Scanning {ticker_symbol}... ({i + 1}/{total_tickers})")
        
        try:
            ticker = yf.Ticker(ticker_symbol)
            
            # Fetch Price and Market Cap
            try:
                current_price = ticker.fast_info.last_price
                market_cap = ticker.fast_info.market_cap
            except:
                continue
                
            # Filter 1: Check Price Range
            if current_price is None or not (min_price <= current_price <= max_price):
                continue
                
            # Filter 2: If Microcap scan, check Market Cap Range
            if is_microcap:
                if market_cap is None or not (min_cap <= market_cap <= max_cap):
                    continue
                
            # Filter 3: Check for Options Availability
            expirations = ticker.options 
            if not expirations:
                continue
                
            # Filter 4: Verify Call Options and Calculate Volume
            nearest_expiry = expirations[0]
            opt_chain = ticker.option_chain(nearest_expiry)
            
            if not opt_chain.calls.empty:
                # Sum the volume of all calls to gauge liquidity
                total_call_volume = opt_chain.calls['volume'].sum()
                
                if total_call_volume > 0:
                    stock_data = {
                        "Ticker": ticker_symbol,
                        "Price": f"${current_price:.2f}",
                        "Call Volume": total_call_volume,
                        "Nearest Expiry": nearest_expiry
                    }
                    
                    if is_microcap:
                        stock_data["Market Cap (M)"] = f"${market_cap / 1_000_000:.1f}M"
                        
                    valid_stocks.append(stock_data)
                    
        except Exception:
            pass
            
    # Convert to DataFrame and sort by the Highest Volume
    df = pd.DataFrame(valid_stocks)
    if not df.empty:
        df = df.sort_values(by="Call Volume", ascending=False).reset_index(drop=True)
        
    return df

# ==========================================
# MAIN APP LOGIC
# ==========================================

# Check password before rendering anything else
if not check_password():
    st.stop()

# Initialize global holdings state
if 'current_holdings' not in st.session_state:
    st.session_state.current_holdings = []

st.title("Rodelli's Ultimate Options Scanner")
st.write("Automatically scans the S&P 500, Nasdaq-100, and SmallCap 600 to find the most highly traded options in your price range. Ranked by highest call volume.")
st.divider()

# --- SECTION 1: STANDARD OPTIONS SCANNER ---
st.header("1. Run the Options Scanner (S&P 500 & Nasdaq-100)")
st.write("Automatically scans the largest US companies across both major indexes for stocks priced between **$8 and $60**.")

if st.button("Auto-Scan S&P 500 & Nasdaq", type="primary"):
    with st.spinner("Downloading lists from Wikipedia..."):
        largecap_tickers = get_largecap_tickers()
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    results_df = scan_stocks_for_calls(
        tickers=largecap_tickers, 
        min_price=8.0, 
        max_price=60.0, 
        progress_bar=progress_bar, 
        status_text=status_text, 
        is_microcap=False
    )
    
    status_text.empty()
    progress_bar.empty()
    
    if not results_df.empty:
        results_df['Already Owned'] = results_df['Ticker'].apply(
            lambda x: 'Yes' if x in st.session_state.current_holdings else 'No'
        )
        st.success(f"Found {len(results_df)} active options! Ranked from best (highest volume) to worst.")
        st.dataframe(results_df, use_container_width=True)
    else:
        st.warning("No stocks found matching the criteria today.")

st.divider()

# --- SECTION 2: MICROCAP SCANNER ---
st.header("2. Run the Microcap Scanner (S&P 600 SmallCap)")
st.write("Automatically scans the S&P 600 for smaller companies based on your Market Cap limits.")

col1, col2 = st.columns(2)
with col1:
    price_range = st.slider("Target Stock Price ($)", min_value=1.0, max_value=100.0, value=(8.0, 60.0), step=1.0)
with col2:
    cap_range = st.slider("Target Market Cap (Millions)", min_value=10, max_value=2000, value=(50, 300), step=10)

min_cap_dollars = cap_range[0] * 1_000_000
max_cap_dollars = cap_range[1] * 1_000_000

if st.button("Auto-Scan SmallCaps", type="primary"):
    with st.spinner("Downloading SmallCap list from Wikipedia..."):
        smallcap_tickers = get_smallcap_tickers()
        
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    results_df = scan_stocks_for_calls(
        tickers=smallcap_tickers, 
        min_price=price_range[0], 
        max_price=price_range[1],
        progress_bar=progress_bar,
        status_text=status_text,
        is_microcap=True,
        min_cap=min_cap_dollars,
        max_cap=max_cap_dollars
    )
    
    status_text.empty()
    progress_bar.empty()
    
    if not results_df.empty:
        results_df['Already Owned'] = results_df['Ticker'].apply(
            lambda x: 'Yes' if x in st.session_state.current_holdings else 'No'
        )
        st.success(f"Found {len(results_df)} active smallcap options! Ranked from best (highest volume) to worst.")
        st.dataframe(results_df, use_container_width=True)
    else:
        st.warning("No stocks found matching the Price, Market Cap, and Options criteria today.")

st.divider()

# --- SECTION 3: UPLOAD PORTFOLIO ---
st.header("3. Upload Robinhood Portfolio (Optional)")
st.write("Upload your portfolio here. The scanners above will automatically cross-reference this data to tell you what you already own.")

uploaded_file = st.file_uploader("Upload your Robinhood positions CSV file", type=["csv"])

if uploaded_file is not None:
    try:
        portfolio_df = pd.read_csv(uploaded_file)
        if 'Symbol' in portfolio_df.columns:
            portfolio = portfolio_df.dropna(subset=['Symbol']).copy()
            st.success("Robinhood file loaded successfully! You can now run the scanners above.")
            
            st.session_state.current_holdings = portfolio['Symbol'].tolist()
            
            with st.expander("View Current Portfolio Snapshot"):
                cols_to_show = [col for col in ['Symbol', 'Quantity', 'Average Price', 'Equity'] if col in portfolio.columns]
                st.dataframe(portfolio[cols_to_show], use_container_width=True)
        else:
            st.error("Error: The uploaded CSV does not contain a 'Symbol' column.")
    except Exception as e:
        st.error(f"Error reading the file: {e}")
