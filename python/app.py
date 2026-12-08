from http import client
import json
import os
import queue
import time
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import base64

IMAGES = {
    "Hemat": "python/images/hemat.png",
    "Normal": "python/images/normal.png",
    "Boros": "python/images/boros.png",
}


@st.cache_data(show_spinner=False)
def img_b64(path):
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except FileNotFoundError:
        return ""


# ----------------------------------------------------------------------------
# KONFIGURASI UMUM
# ----------------------------------------------------------------------------
TZ = ZoneInfo("Asia/Jakarta")

FEATURES = [
    "temp",
    "hum",
    "obstacle",
    "light_room",
    "light_load",
    "motion",
    "idle_sec"
]

LABELS = ["Hemat", "Normal", "Boros"]
COLORS = {
    "Hemat": "#22a06b",
    "Normal": "#3b82f6",
    "Boros": "#e5484d",
    "N/A": "#8a8f98"
}

ALERT_LABEL = "Boros"
MAX_HISTORY = 3000
RNG = np.random.default_rng()

st.set_page_config(
    page_title="VOLTRIX Dashboard",
    page_icon="python/images/logo.png",
    layout="wide"
)


def secret(key, default=""):
    """Ambil kredensial dari st.secrets / environment."""
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass

    return os.environ.get(key, default)


def rp(x):
    """Format Rupiah gaya Indonesia: Rp1.444,70"""
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "Rp" + s


def show_chart(fig, key):
    try:
        st.plotly_chart(fig, width="stretch", key=key)
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, key=key)


def show_df(df, **kw):
    try:
        st.dataframe(df, width="stretch", hide_index=True, **kw)
    except TypeError:
        st.dataframe(df, use_container_width=True, hide_index=True, **kw)


# ----------------------------------------------------------------------------
# MODEL: load model.pkl / model demo untuk simulasi
# ----------------------------------------------------------------------------
def gen_features(rng, label, idle=None, motion=None):
    """Generator data sintetis per kelas."""

    temp = rng.normal(30, 1.5)
    hum = rng.normal(65, 6)

    if label == "Hemat":
        load, room = rng.normal(350, 120), rng.normal(600, 250)
    elif label == "Normal":
        load, room = rng.normal(3000, 200), rng.normal(1900, 300)
    else:
        load, room = rng.normal(3000, 200), rng.normal(2500, 350)

    if motion is None:
        motion = 0 if label == "Boros" else int(
            rng.random() < (0.6 if label == "Normal" else 0.3)
        )

        if label == "Boros" and rng.random() < 0.05:
            motion = 1

    if idle is None:
        if motion == 1:
            idle = rng.uniform(0, 5)
        elif label == "Boros":
            idle = rng.uniform(100, 900)
        elif label == "Normal":
            idle = rng.uniform(5, 90)
        else:
            idle = rng.uniform(5, 900)

    # Obstacle ditambahkan agar sesuai dengan fitur model VOLTRIX
    obstacle = int(motion == 1)
    load, room = 4095 - load, 4095 - room

    return {
        "temp": round(float(temp), 1),
        "hum": round(float(hum), 1),
        "obstacle": obstacle,
        "light_room": int(np.clip(room, 0, 4095)),
        "light_load": int(np.clip(load, 0, 4095)),
        "motion": int(motion),
        "idle_sec": int(idle),
    }


@st.cache_resource(show_spinner=False)
def train_demo_model():
    from sklearn.ensemble import RandomForestClassifier

    rng = np.random.default_rng(42)
    rows = []

    for _ in range(900):
        true = rng.choice(LABELS)
        row = gen_features(rng, true)

        row["label"] = (
            rng.choice(LABELS) if rng.random() < 0.04 else true
        )

        rows.append(row)

    df = pd.DataFrame(rows)

    clf = RandomForestClassifier(
        n_estimators=120,
        min_samples_leaf=3,
        random_state=42
    )

    clf.fit(df[FEATURES], df["label"])

    return {
        "model": clf,
        "features": FEATURES,
        "source": "Model DEMO (data sintetis)"
    }


@st.cache_resource(show_spinner=False)
def load_model(path, mtime):
    """Load model.pkl."""

    import joblib

    obj = joblib.load(path)

    if isinstance(obj, dict):
        return {
            "model": obj["model"],
            "features": obj.get("features", FEATURES),
            "source": f"Model lokal: {os.path.basename(path)}",
        }

    return {
        "model": obj,
        "features": FEATURES,
        "source": f"Model lokal: {os.path.basename(path)}",
    }


def predict(bundle, feats):
    X = pd.DataFrame(
        [[feats[f] for f in bundle["features"]]],
        columns=bundle["features"]
    )

    model = bundle["model"]
    pred = str(model.predict(X)[0])

    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(X)[0]
        classes = [str(c) for c in model.classes_]

        return (
            pred,
            float(np.max(proba)),
            dict(zip(classes, map(float, proba)))
        )

    return pred, None, {}


# ----------------------------------------------------------------------------
# SUMBER DATA: MQTT & SIMULASI
# ----------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_mqtt(host, port, topic, user, pwd, tls):
    import paho.mqtt.client as mqtt

    src = SimpleNamespace(
        q=queue.Queue(maxsize=2000),
        connected=False,
        error="",
        client=None
    )

    try:
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:
        c = mqtt.Client()

    def on_connect(client, userdata, flags, rc, *a):
        code = getattr(rc, "value", rc)

        src.connected = code == 0
        src.error = "" if code == 0 else f"Gagal terhubung (rc={rc})"

        if code == 0:
            client.subscribe(topic)
            client.subscribe("voltrix/LUCKYGIRLSYNDROME/insight")
            client.subscribe("voltrix/LUCKYGIRLSYNDROME/chat/response")

    def on_disconnect(client, userdata, *a):
        src.connected = False

    def on_message(client, userdata, msg):
      try:
         src.q.put_nowait((time.time(), msg.topic, msg.payload))
      except queue.Full:
         pass

    c.on_connect = on_connect
    c.on_disconnect = on_disconnect
    c.on_message = on_message

    if user:
        c.username_pw_set(user, pwd)

    if tls:
        c.tls_set()

    try:
        c.connect_async(host, int(port), keepalive=30)
        c.loop_start()
    except Exception as e:
        src.error = str(e)

    src.client = c

    return src


def simulate(scenario):
    """Satu sampel simulasi."""

    S = st.session_state
    sim = S.sim

    now = time.time()
    dt = (now - sim["last"]) if sim["last"] else 1.0
    sim["last"] = now

    if scenario == "Auto":
        label = ["Normal", "Boros", "Hemat", "Boros"][
            int((now - sim["t0"]) // 25) % 4
        ]
    else:
        label = scenario

    if label == "Boros":
        motion, idle = 0, max(sim["idle"] + dt, 150)
    else:
        motion = int(
            RNG.random() < (0.5 if label == "Normal" else 0.3)
        )

        idle = (
            RNG.uniform(0, 3)
            if motion
            else min(sim["idle"] + dt, 60)
        )

    sim["idle"] = idle

    return gen_features(
        RNG,
        label,
        idle=idle,
        motion=motion
    )


# ----------------------------------------------------------------------------
# STATE & PEMROSESAN SAMPEL
# ----------------------------------------------------------------------------
def init_state():
    S = st.session_state

    if "history" not in S:
        S.history, S.alerts = [], []
        S.energy_kwh, S.waste_kwh, S.sim_seconds = 0.0, 0.0, 0.0
        S.last_ts, S.open_alert = None, None
        S.msg_ok, S.msg_bad, S.last_error = 0, 0, ""
        S.last_rx = None
        S.sim = {
            "idle": 0.0,
            "last": None,
            "t0": time.time()
        }


def reset_state():
    for k in [
        "history", "alerts", "energy_kwh", "waste_kwh",
        "sim_seconds", "last_ts", "open_alert", "msg_ok",
        "msg_bad", "last_error", "last_rx", "sim"
    ]:
        st.session_state.pop(k, None)

    init_state()


def ingest(raw, ts, bundle, P):
    """Proses satu sampel."""

    S = st.session_state

    feats = {
        k: float(raw[k])
        for k in FEATURES
    }

    feats["motion"] = int(feats["motion"] >= 0.5)
    feats["obstacle"] = int(feats["obstacle"] >= 0.5)

    # --- Label & confidence ---
    proba, src_name = {}, "-"

    if raw.get("label"):
        label = str(raw["label"]).strip().capitalize()

        conf = raw.get("confidence")
        conf = None if conf is None else float(conf)

        if conf is not None and conf > 1:
            conf /= 100.0

        src_name = "Payload perangkat/Edge"

    elif bundle is not None:
        label, conf, proba = predict(bundle, feats)
        label = label.capitalize()
        src_name = bundle["source"]

    else:
        label, conf = "N/A", None

    # --- Energi estimasi ---
    dt = min(ts - S.last_ts, 30.0) if S.last_ts else 0.0
    S.last_ts = ts

    load_on = feats["light_load"] <= P["load_thr"]
    power_w = P["load_w"] if load_on else 0.0

    d_kwh = power_w * dt * P["scale"] / 3.6e6

    S.energy_kwh += d_kwh
    S.sim_seconds += dt * P["scale"]

    if label == ALERT_LABEL:
        S.waste_kwh += d_kwh

    now = datetime.fromtimestamp(ts, TZ)

    # --- Riwayat peringatan ---
    if label == ALERT_LABEL:

        if S.open_alert is None:
            S.alerts.append({
                "waktu": now,
                "status": "Berlangsung",
                "durasi_s": 0.0,
                "confidence": conf,
                **{k: feats[k] for k in FEATURES},
                "kwh_terbuang": 0.0,
            })

            S.open_alert = len(S.alerts) - 1

            if P["notify"]:
                st.toast(
                    "TERDETEKSI PEMBOROSAN: perangkat listrik ON saat ruangan kosong!"
                )

        a = S.alerts[S.open_alert]
        a["durasi_s"] += dt
        a["kwh_terbuang"] += d_kwh

    elif S.open_alert is not None:
        S.alerts[S.open_alert]["status"] = "Selesai"
        S.open_alert = None

    S.history.append({
        "waktu": now,
        **feats,
        "load_on": int(load_on),
        "label": label,
        "confidence": conf,
        "proba": proba,
        "src": src_name,
        "power_w": power_w,
        "d_kwh": d_kwh,
        "energy_kwh": S.energy_kwh,
        "cost_rp": S.energy_kwh * P["tariff"],
    })

    del S.history[:-MAX_HISTORY]


def pull_data(mode, scenario, source, bundle, P):
    S = st.session_state

    if mode == "Simulasi":
        ingest(simulate(scenario), time.time(), bundle, P)
        S.last_rx = time.time()
        return

    if source is None:
        return

    while True:
        try:
            ts, received_topic, payload = source.q.get_nowait()
        except queue.Empty:
            break

        try:
            raw = json.loads(payload.decode("utf-8"))
            if received_topic == "voltrix/LUCKYGIRLSYNDROME/insight":
                if raw.get("insight"):
                    S.ai_insight = raw["insight"]
                    S.ai_insight_label = raw.get("label")
                    S.ai_insight_time = raw.get("generated_at", ts)
                continue

            if received_topic == "voltrix/LUCKYGIRLSYNDROME/chat/response":
                answer = raw.get("response")
                if answer:
                    S.chat_history.append({
                      "role": "assistant",
                      "content": answer
                    })
                continue
            
            missing = [
                k for k in FEATURES
                if k not in raw
            ]

            if missing:
                raise ValueError(f"field hilang: {missing}")

            ingest(raw, ts, bundle, P)

            S.msg_ok += 1
            S.last_rx = ts

        except Exception as e:
            S.msg_bad += 1
            S.last_error = str(e)


# ----------------------------------------------------------------------------
# RENDER
# ----------------------------------------------------------------------------
def style(fig, h=320):
    fig.update_layout(
        height=h + 30,
        margin=dict(l=10, r=10, t=50, b=50),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.15,
            xanchor="center",
            x=0.5
        ),
        hovermode="x unified"
    )

    return fig


def render(mode, bundle, P, window, source):
    S = st.session_state
    if "ai_insight" not in S:
        S.ai_insight = None
        S.ai_insight_label = None
        S.ai_insight_time = None

    if "chat_history" not in S:
        S.chat_history = []


    if not S.history:
        if mode == "MQTT":
            st.info(
                "Menunggu data dari ESP32 via MQTT… "
                "Pastikan topic benar, atau pindah ke Mode Simulasi di sidebar."
            )
        return

    df = pd.DataFrame(S.history)
    cur = S.history[-1]
    dfw = df.tail(window)

    label = cur["label"]
    color = COLORS.get(label, COLORS["N/A"])
    conf = cur["confidence"]

    # Status koneksi
    if mode == "MQTT":
        age = time.time() - S.last_rx if S.last_rx else None

        if age is not None and age > 15:
            st.warning(
                f"Data terakhir diterima {age:.0f} detik lalu. "
                "Cek koneksi ESP32 / broker."
            )

    if label == ALERT_LABEL:
        st.warning(
            "**PERINGATAN BOROS!** perangkat listrik menyala saat ruangan "
            "tidak ada aktivitas. Disarankan untuk mematikan perangkat."
        )

    # ---------- Baris 1: label + sensor ----------
    c1, c2 = st.columns([1.1, 2.2])

    with c1:
        conf_txt = (
            f"{conf * 100:.1f}%"
            if conf is not None
            else "tidak tersedia"
        )

        img = img_b64(IMAGES.get(label, ""))

        img_html = (
            f'<img src="data:image/png;base64,{img}" '
            'style="height:90px;float:right;">'
            if img else ""
        )

        st.markdown(
            f"""
            <div style="border:2px solid {color};
            background:{color}22;border-radius:16px;padding:18px 22px;">
            {img_html}
            <div style="font-size:.85rem;opacity:.7">Prediksi Model</div>
            <div style="font-size:2.8rem;font-weight:800;
            color:{color};line-height:1.15">{label}</div>
            <div style="opacity:.85">Confidence: <b>{conf_txt}</b></div>
            <div style="opacity:.6;font-size:.8rem">
            Sumber: {cur['src']}</div></div>
            """,
            unsafe_allow_html=True,
        )

    with c2:
        m = st.columns(3)

        m[0].metric("Suhu", f"{cur['temp']:.1f} °C")
        m[1].metric("Kelembapan", f"{cur['hum']:.1f} %")
        m[2].metric(
            "Gerakan",
            "Terdeteksi" if cur["motion"] else "Tidak ada"
        )

        m = st.columns(3)

        m[0].metric("Cahaya ruangan", f"{cur['light_room']:.0f}")

        m[1].metric(
            "Status perangkat listrik",
            "ON" if cur["load_on"] else "OFF",
            help=f"light_load = {cur['light_load']:.0f} "
            f"(ambang ON ≤ {P['load_thr']})"
        )

        m[2].metric(
            "Idle",
            f"{cur['idle_sec']:.0f} detik",
            help="Detik sejak gerakan terakhir (firmware)"
        )

    st.caption(
        f"Update terakhir: {cur['waktu']:%d %b %Y %H:%M:%S} WIB "
        f"· total sampel: {len(df)}"
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "Real-time",
        "Energi & Biaya",
        "Riwayat Peringatan",
        "Data & Model",
        "VOLTRIX AI"
    ])

    # ---------- TAB 1 ----------
    with tab1:
        a, b = st.columns(2)

        with a:
            fig = go.Figure()

            fig.add_trace(go.Scatter(
                x=dfw["waktu"],
                y=dfw["light_room"],
                name="light_room",
                mode="lines"
            ))

            fig.add_trace(go.Scatter(
                x=dfw["waktu"],
                y=dfw["light_load"],
                name="light_load",
                mode="lines"
            ))

            fig.add_hline(
                y=P["load_thr"],
                line_dash="dot",
                annotation_text="ambang perangkat listrik ON"
            )

            fig.update_layout(title="Intensitas cahaya (ADC)")
            show_chart(style(fig), "ch_light")

        with b:
            fig = go.Figure()

            fig.add_trace(go.Scatter(
                x=dfw["waktu"],
                y=dfw["temp"],
                name="Suhu (°C)",
                mode="lines"
            ))

            fig.add_trace(go.Scatter(
                x=dfw["waktu"],
                y=dfw["hum"],
                name="Kelembapan (%)",
                mode="lines",
                yaxis="y2"
            ))

            fig.update_layout(
                title="Suhu & kelembapan",
                yaxis=dict(title="°C"),
                yaxis2=dict(
                    title="%",
                    overlaying="y",
                    side="right"
                )
            )

            show_chart(style(fig), "ch_th")

        a, b = st.columns([2, 1])

        with a:
            fig = go.Figure()

            fig.add_trace(go.Scatter(
                x=dfw["waktu"],
                y=dfw["confidence"].astype(float) * 100,
                mode="lines+markers",
                line=dict(color="#8a8f98", width=1),
                marker=dict(
                    size=8,
                    color=[
                        COLORS.get(l, "#8a8f98")
                        for l in dfw["label"]
                    ]
                ),
                text=dfw["label"],
                hovertemplate="%{text}: %{y:.1f}%<extra></extra>",
                name="Confidence"
            ))

            fig.update_layout(
                title="Confidence prediksi (warna titik = label)",
                yaxis=dict(title="%", range=[0, 105])
            )

            show_chart(style(fig), "ch_conf")

        with b:
            pr = cur["proba"]

            if pr:
                fig = go.Figure(go.Bar(
                    x=list(pr.values()),
                    y=list(pr.keys()),
                    orientation="h",
                    marker_color=[
                        COLORS.get(k.capitalize(), "#8a8f98")
                        for k in pr
                    ]
                ))

                fig.update_layout(
                    title="Probabilitas per kelas",
                    xaxis=dict(range=[0, 1])
                )

                show_chart(style(fig), "ch_proba")

            else:
                st.info(
                    "Probabilitas per kelas tidak tersedia "
                    "(label berasal dari payload tanpa proba)."
                )

    # ---------- TAB 2 ----------
    with tab2:
        total = S.energy_kwh
        cost = total * P["tariff"]

        avg_w = (
            (total * 1000) / (S.sim_seconds / 3600)
            if S.sim_seconds > 0 else 0
        )

        proj_kwh = avg_w * 720 / 1000
        waste_cost = S.waste_kwh * P["tariff"]

        pct = (
            S.waste_kwh / total * 100
            if total > 0 else 0
        )

        k = st.columns(5)

        k[0].metric(
            "Daya perangkat listrik saat ini",
            f"{cur['power_w']:.0f} W"
        )

        k[1].metric(
            "Estimasi energi terpakai",
            f"{total:.4f} kWh"
        )

        k[2].metric(
            "Estimasi biaya",
            rp(cost)
        )

        k[3].metric(
            "Estimasi proyeksi 30 hari",
            f"{proj_kwh:.2f} kWh",
            help=f"≈ {rp(proj_kwh * P['tariff'])} "
            f"· rata-rata {avg_w:.1f} W × 720 jam"
        )

        k[4].metric(
            "Energi terbuang (Boros)",
            f"{S.waste_kwh:.4f} kWh",
            delta=f"{pct:.0f}% dari total · {rp(waste_cost)}",
            delta_color="inverse"
        )

        st.caption(
            f"Asumsi: daya perangkat listrik {P['load_w']:.0f} W "
            f"(dihitung hanya saat perangkat ON), tarif "
            f"{rp(P['tariff'])}/kWh, percepatan waktu {P['scale']}×. "
            "Ini estimasi simulasi, bukan pengukuran PLN / tagihan resmi."
        )

        if P["scale"] != 1:
            st.warning(
                f"⏩ Waktu dipercepat {P['scale']}× "
                "(hanya demo). Angka kWh dan biaya TIDAK "
                "mencerminkan waktu nyata."
            )

        a, b = st.columns([2, 1])

        with a:
            fig = go.Figure()

            fig.add_trace(go.Scatter(
                x=dfw["waktu"],
                y=dfw["energy_kwh"],
                name="Energi (kWh)",
                fill="tozeroy",
                mode="lines"
            ))

            fig.add_trace(go.Scatter(
                x=dfw["waktu"],
                y=dfw["cost_rp"],
                name="Biaya (Rp)",
                yaxis="y2",
                mode="lines"
            ))

            fig.update_layout(
                title="Akumulasi energi & biaya",
                yaxis=dict(title="kWh"),
                yaxis2=dict(
                    title="Rp",
                    overlaying="y",
                    side="right"
                )
            )

            show_chart(style(fig), "ch_energy")

        with b:
            g = (
                df.groupby("label")["d_kwh"]
                .sum()
                .reindex(LABELS)
                .fillna(0)
            )

            fig = go.Figure(go.Bar(
                x=g.index,
                y=g.values,
                marker_color=[COLORS[l] for l in g.index]
            ))

            fig.update_layout(title="Energi per kelas (kWh)")
            show_chart(style(fig), "ch_energy_label")

    # ---------- TAB 3 ----------
    with tab3:
        n_alert = len(S.alerts)

        st.metric("Jumlah kejadian Boros", n_alert)

        if n_alert == 0:
            st.success("Belum ada peringatan Boros. ★")

        else:
            adf = pd.DataFrame(S.alerts)

            adf["waktu"] = adf["waktu"].dt.strftime(
                "%d %b %Y %H:%M:%S"
            )

            adf["confidence"] = adf["confidence"].apply(
                lambda v: None
                if v is None or pd.isna(v)
                else round(v * 100, 1)
            )

            adf["durasi_s"] = adf["durasi_s"].round(0)
            adf["kwh_terbuang"] = adf["kwh_terbuang"].round(5)

            adf = adf.rename(columns={
                "confidence": "confidence_%",
                "durasi_s": "durasi (s)",
                "kwh_terbuang": "kWh terbuang"
            })

            adf = adf.iloc[::-1]

            show_df(adf)

            st.download_button(
                "Unduh riwayat peringatan (CSV)",
                adf.to_csv(index=False).encode(),
                "riwayat_peringatan_boros.csv",
                "text/csv"
            )

    # ---------- TAB 4 ----------
    with tab4:
        st.write(f"**Sumber prediksi saat ini:** {cur['src']}")

        if mode == "MQTT":
            st.write(
                f"Pesan valid: **{S.msg_ok}** "
                f"· pesan gagal parse: **{S.msg_bad}**"
                + (
                    f" · error terakhir: `{S.last_error}`"
                    if S.last_error else ""
                )
            )

        show_cols = (
            ["waktu"] + FEATURES +
            ["load_on", "label", "confidence", "power_w"]
        )

        show_df(df[show_cols].tail(50).iloc[::-1])

        export = df[["waktu"] + FEATURES + ["label"]].copy()

        st.download_button(
            "Unduh data log (CSV)",
            export.to_csv(index=False).encode(),
            "voltrix_log.csv",
            "text/csv",
            help="Bisa dipakai sebagai bahan dataset (cek & koreksi label dulu)."
        )

        with st.expander("Format payload MQTT yang diharapkan"):
            st.code(
                json.dumps({
                    "temp": 29.8,
                    "hum": 64.0,
                    "obstacle": 1,
                    "light_room": 1850,
                    "light_load": 3010,
                    "motion": 1,
                    "idle_sec": 3,
                    "label": "Normal",
                    "confidence": 0.91
                }, indent=2),
                language="json"
            )

            st.caption(
                "`label` & `confidence` opsional: jika tidak ada, "
                "dashboard memprediksi dengan model.pkl lokal."
            )

    # ---------- TAB 5: AI ASSISTANT ----------
    with tab5:
        st.subheader("VOLTRIX AI")

        if S.ai_insight:
            if S.ai_insight_label:
                st.caption(
                    f"Berdasarkan prediksi ML: {S.ai_insight_label}"
                )

            st.markdown(S.ai_insight)
        else:
            st.info("Menunggu AI Insight dari Gemini...")

        st.divider()

        st.subheader("Tanya VOLTRIX AI")

        for message in S.chat_history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        user_prompt = st.chat_input(
            "Tanyakan sesuatu tentang penggunaan energi..."
        )

        if user_prompt:
            S.chat_history.append({
                "role": "user",
                "content": user_prompt
            })

            if source and source.connected and source.client:
                payload = {
                    "messages": S.chat_history
                }

                result = source.client.publish(
                    "voltrix/LUCKYGIRLSYNDROME/chat/request",
                    json.dumps(payload, ensure_ascii=False),
                    qos=1
                )

                if result.rc != 0:
                    st.error("Gagal mengirim pertanyaan ke AI.")
            else:
                st.error("MQTT belum terhubung.")

# ----------------------------------------------------------------------------
# MAIN
# ----------------------------------------------------------------------------
def main():
    init_state()

    st.markdown("""
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap" rel="stylesheet">
    <style>
    html, body, .stApp, .stApp * { font-family: 'Inter', sans-serif !important; }
    [data-testid="stIconMaterial"], .material-symbols-rounded { font-family: 'Material Symbols Rounded' !important; }
    </style>
    """, unsafe_allow_html=True)

    st.markdown("""
    <style>
    [data-testid="stToast"] {
        background-color: #e5484d;
        color: white;
        border: 2px solid #b91c1c;
    }
    [data-testid="stToast"] * { color: white; }
    </style>
    """, unsafe_allow_html=True)

    col_logo, col_title = st.columns(
        [1, 12],
        vertical_alignment="center"
    )

    with col_logo:
        st.image("python/images/logo.png", width=60)

    with col_title:
        st.title("VOLTRIX", anchor=False)

    st.subheader("Intelligent Energy Monitoring", anchor=False)

    st.caption(
        "Klasifikasi pemakaian perangkat listrik: "
        "**Hemat / Normal / Boros** dari DHT11, LDR ruangan, "
        "LDR perangkat listrik, PIR, dan sensor obstacle."
    )

    with st.sidebar:
        st.header("Pengaturan")

        mode = st.radio(
            "Sumber data",
            ["Simulasi", "MQTT"],
            help="Simulasi = tanpa hardware / tanpa broker."
        )

        scenario, source = "Auto", None

        if mode == "Simulasi":
            scenario = st.selectbox(
                "Skenario simulasi",
                ["Auto", "Hemat", "Normal", "Boros"],
                format_func=lambda s: {
                    "Auto": "Auto",
                    "Hemat": "Hemat",
                    "Normal": "Normal",
                    "Boros": "Boros"
                }[s]
            )

        else:
            # KONFIGURASI MQTT VOLTRIX
            host = st.text_input(
                "Broker",
                secret("MQTT_HOST", "192.168.137.204")
            )

            port = st.number_input(
                "Port",
                1,
                65535,
                int(secret("MQTT_PORT", 1883))
            )

            topic = st.text_input(
                "Topic",
                secret("MQTT_TOPIC", "voltrix/LUCKYGIRLSYNDROME/prediction")
            )

            user = st.text_input(
                "Username",
                secret("MQTT_USER", "voltrix_user")
            )

            pwd = st.text_input(
                "Password",
                secret("MQTT_PASS", ""),
                type="password"
            )

            tls = st.checkbox(
                "TLS (HiveMQ Cloud: port 8883)",
                value=int(port) == 8883
            )

            try:
                source = get_mqtt(
                    host,
                    int(port),
                    topic,
                    user,
                    pwd,
                    tls
                )

                if st.button("Hubungkan ulang"):
                    try:
                        source.client.loop_stop()
                        source.client.disconnect()
                    except Exception:
                        pass

                    get_mqtt.clear()
                    st.rerun()

                if source.connected:
                    st.success("MQTT terhubung")
                else:
                    st.warning(
                        source.error or "Menghubungkan ke broker…"
                    )

            except ImportError:
                st.error("Install dulu: `pip install paho-mqtt`")

        st.divider()

        refresh = st.slider(
            "Interval refresh (detik)",
            1, 5, 2
        )

        window = st.slider(
            "Jumlah titik grafik",
            30, 600, 120, step=10
        )

        notify = st.checkbox(
            "Notifikasi pop-up ketika terdeteksi Boros",
            value=True
        )

        st.subheader("Perangkat listrik & tarif")

        load_w = st.number_input(
            "Daya perangkat listrik (W) — asumsi",
            1.0, 5000.0, 5.0, step=5.0,
            help="Daya nominal perangkat listrik. Dipakai hanya saat perangkat ON."
        )

        load_thr = st.number_input(
            "Ambang perangkat listrik ON (ADC light_load)",
            0, 4095, 2000, step=50,
            help="LDR: makin terang, nilai makin keci"
        )

        tariff = st.number_input(
            "Tarif (Rp/kWh)",
            0.0, 10000.0, 1444.70, step=10.0
        )

        scale = st.slider(
            "Percepatan waktu energi (×)",
            1, 600,
            60 if mode == "Simulasi" else 1,
            key=f"scale_{mode}",
            help="Live: biarkan 1× agar kWh sesuai waktu nyata. Simulasi/demo: boleh dipercepat."
        )

        st.subheader("Model")

        model_path = st.text_input(
            "Path model.pkl",
            "model.pkl"
        )

        bundle = None

        if os.path.exists(model_path):
            try:
                bundle = load_model(
                    model_path,
                    os.path.getmtime(model_path)
                )

                st.success(
                    f"Model dimuat ({type(bundle['model']).__name__})"
                )

            except Exception as e:
                st.error(f"Gagal memuat model: {e}")

        elif mode == "Simulasi":
            bundle = train_demo_model()

            st.info(
                "model.pkl tidak ditemukan → memakai model DEMO "
                "(data sintetis) untuk simulasi."
            )

        else:
            st.warning(
                "model.pkl tidak ditemukan. "
                "Label hanya tampil jika ada di payload MQTT."
            )

        st.divider()

        if st.button("Reset data & energi"):
            reset_state()
            st.rerun()

    P = dict(
        load_w=load_w,
        load_thr=load_thr,
        tariff=tariff,
        scale=scale,
        notify=notify
    )

    @st.fragment(run_every=refresh)
    def live():
        pull_data(mode, scenario, source, bundle, P)
        render(mode, bundle, P, window, source)

    live()


main()

