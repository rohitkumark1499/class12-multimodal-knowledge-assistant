import streamlit as st

from services.api_client import login_user, APIError


def render_login():

    st.html(
        """
        <style>
        .block-container {
            max-width: 1200px;
            padding-top: 2rem;
            padding-bottom: 2rem;
        }

        .cka-hero {
            min-height: 570px;
            padding: 42px 38px 28px 38px;
            border-radius: 18px;
            color: white;
            background:
                radial-gradient(
                    circle at 82% 26%,
                    rgba(153, 113, 255, 0.45),
                    transparent 35%
                ),
                linear-gradient(
                    135deg,
                    #07164b 0%,
                    #182b82 55%,
                    #7739cb 100%
                );
            box-shadow: 0 8px 28px rgba(30, 30, 90, 0.15);
            box-sizing: border-box;
        }

        .cka-brand {
            display: flex;
            align-items: center;
            gap: 14px;
        }

        .cka-cap {
            font-size: 43px;
        }

        .cka-brand h2 {
            color: white;
            font-size: 27px;
            line-height: 1.2;
            margin: 0;
            font-weight: 750;
        }

        .cka-tagline {
            margin-top: 19px;
            margin-left: 58px;
            color: #e3e8ff;
            font-size: 15px;
            line-height: 1.6;
        }

        .cka-features {
            margin-top: 33px;
            margin-left: 5px;
        }

        .cka-feature {
            display: flex;
            align-items: center;
            gap: 13px;
            margin: 17px 0;
            color: #f4f5ff;
            font-size: 13px;
        }

        .cka-feature-icon {
            width: 24px;
            font-size: 19px;
            text-align: center;
        }

        .cka-illustration {
            width: 100%;
            margin-top: 10px;
        }

        .cka-role-row {
            display: flex;
            gap: 14px;
            margin-top: 26px;
        }

        .cka-role-card {
            flex: 1;
            padding: 14px;
            border-radius: 12px;
            background: #f0f1ff;
            color: #182044;
            min-height: 86px;
        }

        .cka-role-title {
            font-size: 15px;
            font-weight: 700;
        }

        .cka-role-desc {
            margin-top: 5px;
            font-size: 11px;
            line-height: 1.4;
            color: #555d78;
        }

        .cka-signin-title {
            color: #17182b;
            text-align: center;
            font-size: 31px;
            font-weight: 750;
            margin-top: 65px;
            margin-bottom: 3px;
        }

        .cka-signin-subtitle {
            color: #62677c;
            font-size: 12px;
            text-align: center;
            margin-bottom: 29px;
        }

        div[data-testid="stTextInput"] input {
            height: 43px;
            border-radius: 9px;
            border: 1px solid #dedfeb;
        }

        div[data-testid="stFormSubmitButton"] button {
            height: 43px;
            border-radius: 9px;
            background: linear-gradient(
                90deg,
                #5926d9,
                #7134e7
            );
            color: white;
            border: none;
            font-weight: 650;
        }

        div[data-testid="stFormSubmitButton"] button:hover {
            border: none;
            color: white;
            background: #4f20c5;
        }

        .cka-login-note {
            margin-top: 30px;
            text-align: center;
            font-size: 11px;
            color: #81869a;
        }

        @media (max-width: 800px) {
            .cka-hero {
                min-height: auto;
                padding: 28px;
            }

            .cka-signin-title {
                margin-top: 25px;
            }
        }
        </style>
        """,
        
    )

    left, right = st.columns(
        [1.05, 0.95],
        gap="small",
        vertical_alignment="center",
    )

    with left:

        st.html(
            """
            <div class="cka-hero">

                <div class="cka-brand">
                    <div class="cka-cap">🎓</div>

                    <h2>
                        Class 12<br>
                        Knowledge Assistant
                    </h2>
                </div>

                <div class="cka-tagline">
                    An AI-powered study companion for<br>
                    Class 12 students
                </div>

                <div class="cka-features">

                    <div class="cka-feature">
                        <span class="cka-feature-icon">♧</span>
                        Ask questions from any subject
                    </div>

                    <div class="cka-feature">
                        <span class="cka-feature-icon">▧</span>
                        Get answers with diagrams, tables & charts
                    </div>

                    <div class="cka-feature">
                        <span class="cka-feature-icon">▣</span>
                        Source-grounded answers with citations
                    </div>

                    <div class="cka-feature">
                        <span class="cka-feature-icon">⛨</span>
                        Accurate, safe and reliable responses
                    </div>

                </div>

                <svg
                    class="cka-illustration"
                    viewBox="0 0 520 250"
                    xmlns="http://www.w3.org/2000/svg"
                >
                    <defs>
                        <linearGradient id="bookBlue" x1="0" x2="1">
                            <stop offset="0" stop-color="#1265c7"/>
                            <stop offset="1" stop-color="#4f9bfa"/>
                        </linearGradient>

                        <linearGradient id="bookPurple" x1="0" x2="1">
                            <stop offset="0" stop-color="#5330b9"/>
                            <stop offset="1" stop-color="#a16aff"/>
                        </linearGradient>
                    </defs>

                    <!-- Atom illustration -->
                    <g transform="translate(390 35)" fill="none"
                       stroke="#e8ddff" stroke-width="2.4">

                        <ellipse rx="48" ry="18"/>
                        <ellipse rx="48" ry="18" transform="rotate(60)"/>
                        <ellipse rx="48" ry="18" transform="rotate(-60)"/>

                        <circle r="7" fill="#d7c2ff" stroke="none"/>
                    </g>

                    <!-- Physics book -->
                    <path d="M105 100 L365 100 L385 125 L125 125 Z"
                          fill="url(#bookBlue)"/>
                    <path d="M125 125 L385 125 L385 151 L125 151 Z"
                          fill="#1859ac"/>
                    <text x="205" y="118" fill="white"
                          font-size="17" font-weight="bold">Physics</text>

                    <!-- Chemistry book -->
                    <path d="M80 138 L345 138 L365 162 L100 162 Z"
                          fill="url(#bookPurple)"/>
                    <path d="M100 162 L365 162 L365 188 L100 188 Z"
                          fill="#6944bd"/>
                    <text x="175" y="156" fill="white"
                          font-size="16" font-weight="bold">Chemistry</text>

                    <!-- Mathematics book -->
                    <path d="M100 176 L375 176 L395 200 L120 200 Z"
                          fill="#f3a13d"/>
                    <path d="M120 200 L395 200 L395 225 L120 225 Z"
                          fill="#d47b25"/>
                    <text x="175" y="195" fill="white"
                          font-size="15" font-weight="bold">Mathematics</text>

                    <!-- Biology book -->
                    <path d="M120 212 L390 212 L405 234 L135 234 Z"
                          fill="#48b46e"/>
                    <text x="195" y="230" fill="white"
                          font-size="15" font-weight="bold">Biology</text>

                    <!-- Pencil cup -->
                    <path d="M425 150 L475 150 L468 220 L432 220 Z"
                          fill="#c5a7ff"/>
                    <path d="M435 145 L438 95" stroke="#f6c65b"
                          stroke-width="6" stroke-linecap="round"/>
                    <path d="M450 145 L458 88" stroke="#f08c9a"
                          stroke-width="6" stroke-linecap="round"/>
                    <path d="M465 145 L478 103" stroke="#8be0bd"
                          stroke-width="6" stroke-linecap="round"/>

                </svg>

            </div>
            """,
            
        )

    with right:

        st.html(
            """
            <div class="cka-signin-title">
                Sign In
            </div>

            <div class="cka-signin-subtitle">
                Access your Class 12 Knowledge Assistant
            </div>
            """,
            
        )

        with st.form("login_form"):

            username = st.text_input(
                "Username or Email",
                placeholder="Username or Email",
                label_visibility="collapsed",
            )

            password = st.text_input(
                "Password",
                placeholder="Password",
                type="password",
                label_visibility="collapsed",
            )

            submitted = st.form_submit_button(
                "Sign In",
                use_container_width=True,
            )

        if submitted:

            username = username.strip()

            if not username or not password:
                st.error("Please enter your email and password.")

            else:
                with st.spinner("Signing in..."):

                    try:
                        token, user = login_user(
                            username=username,
                            password=password,
                        )

                        st.session_state["access_token"] = token
                        st.session_state["user"] = user
                        st.session_state["authenticated"] = True

                        st.rerun()

                    except APIError as exc:
                        st.error(str(exc))

        st.html(
            """
            <div class="cka-role-row">

                <div class="cka-role-card">
                    <div class="cka-role-title">
                        👑 Admin
                    </div>

                    <div class="cka-role-desc">
                        Upload and manage<br>
                        study materials
                    </div>
                </div>

                <div class="cka-role-card">
                    <div class="cka-role-title">
                        🎓 Student
                    </div>

                    <div class="cka-role-desc">
                        Ask questions and<br>
                        learn from your books
                    </div>
                </div>

            </div>

            <div class="cka-login-note">
                Class 12 Knowledge Assistant
            </div>
            """,
            
        )