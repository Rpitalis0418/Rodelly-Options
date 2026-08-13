import streamlit as st
import yfinance as yf
import pandas as pd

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

def scan_stocks_for_calls(tickers, min_price, max_price):
    valid_stocks = []
    for ticker_symbol in tickers:
        try:
            ticker = yf.Ticker(ticker_symbol)
            current_price = ticker.fast_info.last_price
            
            if current_price is None or not (min_price <= current_price <= max_price):
                continue
                
            expirations = ticker.options 
            if not expirations:
                continue
                
            nearest_expiry = expirations[0]
            opt_chain = ticker.option_chain(nearest_expiry)
            
            if not opt_chain.calls.empty:
                valid_stocks.append({
                    "Ticker": ticker_symbol,
                    "Price": f"${current_price:.2f}",
                    "Nearest Expiry": nearest_expiry,
                    "Calls Available": len(opt_chain.calls)
                })
        except Exception:
            pass
    return pd.DataFrame(valid_stocks)

def scan_microcaps_for_calls(tickers, min_price, max_price, min_cap, max_cap):
    valid_stocks = []
    for ticker_symbol in tickers:
        try:
            ticker = yf.Ticker(ticker_symbol)
            try:
                market_cap = ticker.fast_info.market_cap
                current_price = ticker.fast_info.last_price
            except:
                continue
                
            if market_cap is None or not (min_cap <= market_cap <= max_cap):
                continue
                
            if current_price is None or not (min_price <= current_price <= max_price):
                continue
                
            expirations = ticker.options 
            if not expirations:
                continue
                
            nearest_expiry = expirations[0]
            opt_chain = ticker.option_chain(nearest_expiry)
            
            if not opt_chain.calls.empty:
                valid_stocks.append({
                    "Ticker": ticker_symbol,
                    "Price": f"${current_price:.2f}",
                    "Market Cap (M)": f"${market_cap / 1_000_000:.1f}M",
                    "Nearest Expiry": nearest_expiry,
                    "Calls Available": len(opt_chain.calls)
                })
        except Exception:
            pass
    return pd.DataFrame(valid_stocks)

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
st.write("A unified tool to scan standard liquid stocks and microcaps for actively traded call options.")
st.divider()

# --- SECTION 1: STANDARD OPTIONS SCANNER ---
st.header("1. Run the Options Scanner")
st.write("Scans for highly liquid stocks priced between **$8 and $60**.")

default_tickers = "F, SOFI, RIVN, CCL, PFE, SNAP"
ticker_input = st.text_area("Enter standard stocks to scan (comma separated):", default_tickers, key="standard_input")

if st.button("Start Standard Scan", type="primary"):
    stock_list = [x.strip().upper() for x in ticker_input.split(",") if x.strip()]
    
    with st.spinner("Scanning standard stocks..."):
        results_df = scan_stocks_for_calls(stock_list, min_price=8.0, max_price=60.0)
        
        if not results_df.empty:
            results_df['Already Owned'] = results_df['Ticker'].apply(
                lambda x: 'Yes' if x in st.session_state.current_holdings else 'No'
            )
            st.subheader("Stocks Matching Criteria")
            st.dataframe(results_df, use_container_width=True)
        else:
            st.warning("No stocks found matching the criteria.")

st.divider()

# --- SECTION 2: MICROCAP SCANNER ---
st.header("2. Run the Microcap Scanner")
st.write("Hunts for smaller companies with active option chains based on your Market Cap limits.")

col1, col2 = st.columns(2)
with col1:
    price_range = st.slider("Target Stock Price ($)", min_value=1.0, max_value=100.0, value=(8.0, 60.0), step=1.0)
with col2:
    cap_range = st.slider("Target Market Cap (Millions)", min_value=10, max_value=2000, value=(50, 300), step=10)

min_cap_dollars = cap_range[0] * 1_000_000
max_cap_dollars = cap_range[1] * 1_000_000

default_microcap_tickers = "KOSS, BARK, OUST, LAZR, WISH, CLOV, MVIS, GOEV, ENVX, ASTS"
micro_ticker_input = st.text_area("Enter microcap stocks to scan (comma separated):", default_microcap_tickers, key="micro_input")

if st.button("Start Microcap Scan", type="primary"):
    stock_list = [x.strip().upper() for x in micro_ticker_input.split(",") if x.strip()]
    
    with st.spinner("Scanning microcaps..."):
        results_df = scan_microcaps_for_calls(
            stock_list, 
            min_price=price_range[0], 
            max_price=price_range[1],
            min_cap=min_cap_dollars,
            max_cap=max_cap_dollars
        )
        
        if not results_df.empty:
            results_df['Already Owned'] = results_df['Ticker'].apply(
                lambda x: 'Yes' if x in st.session_state.current_holdings else 'No'
            )
            st.subheader(f"Matching Microcaps (${cap_range[0]}M - ${cap_range[1]}M)")
            st.dataframe(results_df, use_container_width=True)
        else:
            st.warning("No stocks found matching the Price, Market Cap, and Options criteria.")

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
            
            # Save holdings to session state
            st.session_state.current_holdings = portfolio['Symbol'].tolist()
            
            with st.expander("View Current Portfolio Snapshot"):
                cols_to_show = [col for col in ['Symbol', 'Quantity', 'Average Price', 'Equity'] if col in portfolio.columns]
                st.dataframe(portfolio[cols_to_show], use_container_width=True)
        else:
            st.error("Error: The uploaded CSV does not contain a 'Symbol' column.")
    except Exception as e:
        st.error(f"Error reading the file: {e}")
