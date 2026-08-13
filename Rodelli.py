import streamlit as st
import yfinance as yf
import pandas as pd

def check_password():
    """Returns `True` if the user had the correct password."""
    
    def password_entered():
        """Checks whether a password entered by the user is correct."""
        if st.session_state["password"] == "buying options bad":
            st.session_state["authenticated"] = True
            del st.session_state["password"]  # Don't store the password
        else:
            st.session_state["authenticated"] = False

    if "authenticated" not in st.session_state:
        # First run, show input for password
        st.text_input(
            "Enter password to access Rodelli's scanner:", 
            type="password", 
            on_change=password_entered, 
            key="password"
        )
        return False
        
    elif not st.session_state["authenticated"]:
        # Password was incorrect, show input and error
        st.text_input(
            "Enter password to access Rodelli's scanner:", 
            type="password", 
            on_change=password_entered, 
            key="password"
        )
        st.error("Access Denied. Incorrect password.")
        return False
        
    else:
        # Password was correct
        return True

def scan_stocks_for_calls(tickers, min_price=8.0, max_price=60.0):
    """
    Scans a list of tickers for those priced within a specific range 
    that also have call options available.
    """
    valid_stocks = []
    
    for ticker_symbol in tickers:
        try:
            ticker = yf.Ticker(ticker_symbol)
            current_price = ticker.fast_info.last_price
            
            # Filter 1: Check price range
            if current_price is None or not (min_price <= current_price <= max_price):
                continue
                
            # Filter 2: Check for options
            expirations = ticker.options 
            if not expirations:
                continue
                
            # Filter 3: Verify calls exist in the nearest expiration
            nearest_expiry = expirations[0]
            opt_chain = ticker.option_chain(nearest_expiry)
            
            if not opt_chain.calls.empty:
                valid_stocks.append({
                    "Ticker": ticker_symbol,
                    "Price": round(current_price, 2),
                    "Nearest Expiry": nearest_expiry,
                    "Calls Available": len(opt_chain.calls)
                })
                
        except Exception:
            pass
            
    return pd.DataFrame(valid_stocks)

# ==========================================
# MAIN APP LOGIC
# ==========================================

# 1. Check password before rendering anything else
if not check_password():
    st.stop()

# 2. Main App Content (Only runs if password is correct)
st.title("Rodelli's Options Scanner")
st.write("This tool scans for stocks priced between **$8 and $60** that have call options actively traded on Yahoo Finance.")

st.divider()

# 3. Robinhood Portfolio Upload Section
st.header("1. Upload Robinhood Portfolio")
uploaded_file = st.file_uploader("Upload your Robinhood positions CSV file", type=["csv"])

current_holdings = []

if uploaded_file is not None:
    try:
        portfolio_df = pd.read_csv(uploaded_file)
        
        if 'Symbol' in portfolio_df.columns:
            portfolio = portfolio_df.dropna(subset=['Symbol']).copy()
            st.success("Robinhood file loaded successfully!")
            
            st.subheader("Current Portfolio Snapshot")
            cols_to_show = [col for col in ['Symbol', 'Quantity', 'Average Price', 'Equity'] if col in portfolio.columns]
            st.dataframe(portfolio[cols_to_show], use_container_width=True)
            
            # Save holdings to cross-reference later
            current_holdings = portfolio['Symbol'].tolist()
        else:
            st.error("Error: The uploaded CSV does not contain a 'Symbol' column. Are you sure this is a Robinhood export?")
            
    except Exception as e:
        st.error(f"Error reading the file: {e}")

st.divider()

# 4. Scanner Section
st.header("2. Run the Options Scanner")

# Let Rodelli easily modify the list of stocks directly in the web app
default_tickers = "F, PLTR, SOFI, AAPL, AMC, T, CCL, UBER, SNAP, BAC, WBD"
ticker_input = st.text_area("Enter stocks to scan (comma separated):", default_tickers)

if st.button("Start Scan", type="primary"):
    # Clean up the user input into a neat list
    stock_list = [x.strip().upper() for x in ticker_input.split(",") if x.strip()]
    
    with st.spinner("Scanning Yahoo Finance... this may take a moment."):
        results_df = scan_stocks_for_calls(stock_list, min_price=8.0, max_price=60.0)
        
        if not results_df.empty:
            # Cross-reference with Robinhood portfolio
            results_df['Already Owned'] = results_df['Ticker'].apply(lambda x: 'Yes' if x in current_holdings else 'No')
            
            st.subheader("Stocks Matching Criteria")
            st.dataframe(results_df, use_container_width=True)
        else:
            st.warning("No stocks found matching the criteria in the provided list.")
