
import streamlit as st

from banking_service import (
    verify_customer_password,
    get_customer_profile,
    get_customer_accounts,
    get_customer_accounts_count,
    get_recent_transactions
)


st.set_page_config(
    page_title="Banking Virtual Assistant",
    page_icon="🏦",
    layout="centered"
)


# ==========================================
# SESSION INITIALIZATION
# ==========================================

if "customer" not in st.session_state:
    st.session_state.customer = None

if "messages" not in st.session_state:
    st.session_state.messages = []

if "account_page" not in st.session_state:
    st.session_state.account_page = 1


# ==========================================
# LOGIN SCREEN
# ==========================================

if st.session_state.customer is None:

    st.title("🏦 Banking Virtual Assistant")
    st.caption("Welcome! Please sign in to continue.")

    with st.form("login_form"):

        customer_id = st.number_input(
            "Customer ID",
            min_value=1,
            step=1,
            value=1
        )

        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password"
        )

        login_button = st.form_submit_button(
            "Login",
            use_container_width=True
        )

    if login_button:

        if not password:
            st.error("Please enter your password.")

        else:
            try:
                # 1. Verify customer ID and password
                is_valid = verify_customer_password(
                    int(customer_id),
                    password
                )

                if is_valid:

                    # 2. Retrieve customer profile
                    customer = get_customer_profile(
                        int(customer_id)
                    )

                    if customer:
                        st.session_state.customer = customer
                        st.session_state.messages = []
                        st.rerun()

                    else:
                        st.error("Customer profile not found.")

                else:
                    st.error("Incorrect Customer ID or password.")

            except Exception:
                st.error(
                    "Unable to authenticate. Please try again."
                )



# ==========================================
# CHATBOT SCREEN
# ==========================================

else:

    customer = st.session_state.customer
    CUSTOMER_ID = customer["customer_id"]

    st.title("🏦 Banking Virtual Assistant")

    st.write(f"Welcome, **{customer['full_name']}** 👋")
    st.caption(
        f"Customer ID: {CUSTOMER_ID} | "
        f"{customer['city']}, {customer['country']}"
    )

    if st.button("Logout"):
        st.session_state.customer = None
        st.session_state.messages = []
        st.rerun()

    st.divider()


    # ======================================
    # MESSAGE PROCESSING
    # ======================================

    def process_message(message):

        message_lower = message.lower()
 
        # Customer accounts
        if any(word in message_lower for word in ["account", "accounts"]):

            page = st.session_state.account_page

            accounts = get_customer_accounts(
                CUSTOMER_ID,
                page=page,
                page_size=20
            )

            if not accounts:
                return "No more accounts found."

            response = f"### Your accounts — Page {page}\n\n"

            for account in accounts:
                response += (
                    f"- **{account['account_type']}** | "
                    f"ID: {account['account_id']} | "
                    f"{account['currency']} | "
                    f"{account['account_status']}\n"
                )

            return response


        # Recent transactions
        elif any(word in message_lower for word in [
            "transaction", "transactions", "recent activity"
        ]):

            transactions = get_recent_transactions(CUSTOMER_ID)

            if not transactions:
                return "You don't have any transactions available."

            response = "Here are your 10 latest transactions:\n\n"

            for transaction in transactions:
                response += (
                    f"- **{transaction['transaction_type']}** | "
                    f"{transaction['amount']} {transaction['currency']} | "
                    f"{transaction['direction']} | "
                    f"{transaction['posted_at']}\n"
                )

            return response

        # Greeting
        elif any(word in message_lower for word in [
            "hello", "hi", "hey"
        ]):

            return (
                f"Hello {customer['full_name']}! 👋 "
                "How can I help you with your banking today?"
            )

        return (
            "I can currently help you with:\n"
            "- Your accounts\n"
            "- Your recent transactions\n\n"
            "Try asking: **Show me my accounts**"
        )


    # ======================================
    # CHAT HISTORY
    # ======================================

    for message in st.session_state.messages:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])


    # ======================================
    # CHAT INPUT
    # ======================================

    user_input = st.chat_input("Ask about your banking...")

    if user_input:

        st.session_state.messages.append(
            {"role": "user", "content": user_input}
        )

        with st.chat_message("user"):
            st.markdown(user_input)

        try:
            response = process_message(user_input)

        except Exception:
            response = (
                "Sorry, I couldn't retrieve your banking information. "
                "Please try again later."
            )

        st.session_state.messages.append(
            {"role": "assistant", "content": response}
        )

        with st.chat_message("assistant"):
            st.markdown(response)

    # ======================================
    # ACCOUNT PAGINATION
    # ======================================

    col1, col2, col3 = st.columns([1, 2, 1])

    with col1:
        if st.button("Previous", use_container_width=True):
            if st.session_state.account_page > 1:
                st.session_state.account_page -= 1
                st.rerun()

    with col2:
        st.write(
            f"Account page: {st.session_state.account_page}"
        )

    with col3:
        if st.button("Next", use_container_width=True):
            st.session_state.account_page += 1
            st.rerun()
            
