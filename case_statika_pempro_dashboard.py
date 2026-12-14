# -*- coding: utf-8 -*-
"""
Dashboard Analisis Balok - dibuat dari kode asli case_statika_pempro.py
Jalankan dengan:
    python -m streamlit run case_statika_pempro_dashboard.py
"""

import math
import io
import os
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st


# ============================================================
# 1. FUNGSI PERHITUNGAN ASLI
# ============================================================

def uraikan_miring(nilai, sudut):
    rad = math.radians(sudut)
    px = nilai * math.cos(rad)
    py = nilai * math.sin(rad)
    return px, py


def normalisasi_tumpuan(teks_tumpuan):
    t = str(teks_tumpuan).strip().lower()
    if "roll" in t and "sendi" in t:
        if t.startswith("roll"):
            return "roll_sendi"
        return "sendi_roll"
    if "kantilever" in t and ("kiri" in t or "left" in t):
        return "kantilever_kiri"
    if "kantilever" in t and ("kanan" in t or "right" in t):
        return "kantilever_kanan"
    return t


def hitung_reaksi_statis_tertentu(L, tumpuan, beban_rows):
    sum_fx = 0.0
    sum_fy = 0.0
    sum_ma_eksternal = 0.0
    sum_mb_eksternal = 0.0

    for b in beban_rows:
        jenis, nilai, pos, sudut, q_akhir, pos_akhir = b

        if jenis == "titik":
            sum_fy += nilai
            sum_ma_eksternal += nilai * pos
            sum_mb_eksternal += nilai * (L - pos)

        elif jenis == "miring":
            px, py = uraikan_miring(nilai, sudut)
            sum_fx += px
            sum_fy += py
            sum_ma_eksternal += py * pos
            sum_mb_eksternal += py * (L - pos)

        elif jenis == "merata":
            w_tot = nilai * L
            sum_fy += w_tot
            sum_ma_eksternal += w_tot * (L / 2.0)
            sum_mb_eksternal += w_tot * (L / 2.0)

        elif jenis == "merata_sebagian":
            a_m = max(0.0, min(pos, pos_akhir))
            b_m = min(L, max(pos, pos_akhir))
            panjang_m = max(0.0, b_m - a_m)
            w_tot = nilai * panjang_m
            x_tengah = a_m + panjang_m / 2.0
            sum_fy += w_tot
            sum_ma_eksternal += w_tot * x_tengah
            sum_mb_eksternal += w_tot * (L - x_tengah)

        elif jenis == "segitiga":
            w_tot = 0.5 * q_akhir * L
            x_tengah = (2.0 / 3.0) * L
            sum_fy += w_tot
            sum_ma_eksternal += w_tot * x_tengah
            sum_mb_eksternal += w_tot * (L - x_tengah)

    HA = VA = MA = HB = VB = MB = 0.0

    if tumpuan == "sendi_roll":
        HA = -sum_fx
        VB = sum_ma_eksternal / L
        VA = sum_fy - VB

    elif tumpuan == "roll_sendi":
        HB = -sum_fx
        VB = sum_ma_eksternal / L
        VA = sum_fy - VB

    elif tumpuan == "kantilever_kiri":
        HA = -sum_fx
        VA = sum_fy
        MA = -sum_ma_eksternal

    elif tumpuan == "kantilever_kanan":
        HB = -sum_fx
        VB = sum_fy
        MB = sum_mb_eksternal

    return HA, VA, MA, HB, VB, MB


def hitung_keadaan(x, L, tumpuan, reaksi, beban_rows,
                   include_beban_di_x=True, include_reaksi_kanan=False):
    HA, VA, MA, HB, VB, MB = reaksi
    tol = 1e-9

    n_val = HA
    d_val = VA
    m_val = MA + VA * x

    for b in beban_rows:
        jenis, nilai, pos, sudut, q_akhir, pos_akhir = b

        if include_beban_di_x:
            aktif_titik = (x >= pos - tol)
        else:
            aktif_titik = (x > pos + tol)

        if jenis == "titik":
            if aktif_titik:
                d_val -= nilai
            if x > pos + tol:
                m_val -= nilai * (x - pos)

        elif jenis == "miring":
            px, py = uraikan_miring(nilai, sudut)
            if aktif_titik:
                n_val += px
                d_val -= py
            if x > pos + tol:
                m_val -= py * (x - pos)

        elif jenis == "merata":
            d_val -= nilai * x
            m_val -= 0.5 * nilai * (x ** 2)

        elif jenis == "merata_sebagian":
            a_m = max(0.0, min(pos, pos_akhir))
            b_m = min(L, max(pos, pos_akhir))
            if x > a_m + tol:
                panjang_aktif = max(0.0, min(x, b_m) - a_m)
                w_aktif = nilai * panjang_aktif
                lengan = (x - a_m) - (0.5 * panjang_aktif)
                d_val -= w_aktif
                m_val -= w_aktif * lengan

        elif jenis == "segitiga":
            w_aktif = 0.5 * (q_akhir * (x / L)) * x
            d_val -= w_aktif
            m_val -= w_aktif * (x / 3.0)

    if include_reaksi_kanan and abs(x - L) <= tol:
        n_val += HB
        d_val += VB
        m_val += MB

    if abs(n_val) < 1e-9:
        n_val = 0.0
    if abs(d_val) < 1e-9:
        d_val = 0.0
    if abs(m_val) < 1e-9:
        m_val = 0.0

    return n_val, d_val, m_val


def hitung_hasil(L, pembagi, tumpuan, beban_rows):
    jarak = [round((L / pembagi) * i, 3) for i in range(pembagi + 1)]
    reaksi = hitung_reaksi_statis_tertentu(L, tumpuan, beban_rows)
    HA, VA, MA, HB, VB, MB = reaksi

    pos_lompat_gaya = []
    for b in beban_rows:
        jenis, _, pos, _, _, _ = b
        if jenis in ("titik", "miring"):
            pos_lompat_gaya.append(round(pos, 3))

    semua_x = sorted(set(jarak + pos_lompat_gaya + [0.0, round(L, 3)]))
    x_N, N_list, x_D, D_list, x_M, M_list = [], [], [], [], [], []

    for x in semua_x:
        is_akhir = abs(x - L) < 1e-6
        ada_lompat_gaya = any(abs(x - p) < 1e-6 for p in pos_lompat_gaya)

        if is_akhir:
            if ada_lompat_gaya:
                n_sblm, d_sblm, _ = hitung_keadaan(
                    x, L, tumpuan, reaksi, beban_rows,
                    include_beban_di_x=False, include_reaksi_kanan=False)
                x_N.append(x); N_list.append(n_sblm)
                x_D.append(x); D_list.append(d_sblm)

            n_pre, d_pre, _ = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows,
                include_beban_di_x=True, include_reaksi_kanan=False)
            n_post, d_post, _ = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows,
                include_beban_di_x=True, include_reaksi_kanan=True)

            x_N.extend([x, x]); N_list.extend([n_pre, n_post])
            x_D.extend([x, x]); D_list.extend([d_pre, d_post])

        elif ada_lompat_gaya:
            n_kiri, d_kiri, _ = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows,
                include_beban_di_x=False, include_reaksi_kanan=False)
            n_kanan, d_kanan, _ = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows,
                include_beban_di_x=True, include_reaksi_kanan=False)
            x_N.extend([x, x]); N_list.extend([n_kiri, n_kanan])
            x_D.extend([x, x]); D_list.extend([d_kiri, d_kanan])

        else:
            n_val, d_val, _ = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows,
                include_beban_di_x=True, include_reaksi_kanan=False)
            x_N.append(x); N_list.append(n_val)
            x_D.append(x); D_list.append(d_val)

        if is_akhir and abs(MB) > 1e-9:
            _, _, m_pre = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows,
                include_beban_di_x=True, include_reaksi_kanan=False)
            _, _, m_post = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows,
                include_beban_di_x=True, include_reaksi_kanan=True)
            x_M.extend([x, x]); M_list.extend([m_pre, m_post])
        else:
            _, _, m_val = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows,
                include_beban_di_x=True, include_reaksi_kanan=True)
            x_M.append(x); M_list.append(m_val)

    return reaksi, x_N, N_list, x_D, D_list, x_M, M_list


def baca_file_input(file):
    """Membaca format CSV/TXT asli: baris pertama data L,pembagi,tumpuan,
    satu baris kosong, lalu tabel beban."""
    raw = file.getvalue()
    utama = pd.read_csv(io.BytesIO(raw), nrows=1)
    L = float(utama.loc[0, "L"])
    pembagi = int(utama.loc[0, "pembagi"])
    tumpuan = normalisasi_tumpuan(utama.loc[0, "tumpuan"])
    beban_df = pd.read_csv(io.BytesIO(raw), skiprows=2)
    beban_rows = []
    for _, r in beban_df.iterrows():
        beban_rows.append([
            str(r["jenis"]).strip().lower(),
            float(r["nilai"]), float(r["posisi"]), float(r["sudut"]),
            float(r["q_akhir"]), float(r["posisi_akhir"])
        ])
    return L, pembagi, tumpuan, beban_rows


# ============================================================
# 2. TAMPILAN STREAMLIT
# ============================================================

st.set_page_config(page_title="Analisis Balok", page_icon="📐", layout="wide")

st.markdown("""
<style>
    .main {background-color: #f6f8fc;}
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
    .hero {
        padding: 1.35rem 1.6rem; border-radius: 18px;
        background: linear-gradient(115deg, #172554, #1d4ed8);
        color: white; margin-bottom: 1rem;
    }
    .hero h1 {color: white; margin: 0; font-size: 2rem;}
    .hero p {color: #dbeafe; margin: .35rem 0 0 0;}
    div[data-testid="stMetric"] {
        background: white; padding: 14px 16px; border-radius: 14px;
        border: 1px solid #e5eaf3;
    }
</style>
<div class="hero">
  <h1>📐 Dashboard Analisis Balok</h1>
  <p>Perhitungan reaksi tumpuan serta bidang gaya normal, lintang, dan momen.</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("Input analisis")
    mode = st.radio("Sumber data", ["Input manual", "Unggah file TXT/CSV"])
    st.caption("Gunakan satuan konsisten: beban kN, panjang m, momen kNm.")

L = None
pembagi = None
tumpuan = None
beban_rows = []

if mode == "Unggah file TXT/CSV":
    uploaded = st.file_uploader("Pilih file input balok", type=["txt", "csv"])
    if uploaded is not None:
        try:
            L, pembagi, tumpuan, beban_rows = baca_file_input(uploaded)
            st.success(f"File berhasil dibaca: L = {L:g} m, {len(beban_rows)} beban.")
        except Exception as e:
            st.error(f"Format file belum terbaca: {e}")
            st.info("File harus mengikuti format input asli: baris pertama berisi L,pembagi,tumpuan; setelah satu baris kosong diikuti tabel beban.")
else:
    c1, c2, c3 = st.columns(3)
    with c1:
        L = st.number_input("Panjang balok, L (m)", min_value=0.1, value=6.0, step=0.5)
    with c2:
        pembagi = st.number_input("Jumlah pembagi", min_value=2, max_value=500, value=20, step=1)
    with c3:
        pilihan = st.selectbox("Jenis tumpuan", [
            "sendi_roll", "roll_sendi", "kantilever_kiri", "kantilever_kanan"
        ], format_func=lambda x: {
            "sendi_roll": "Sendi – Rol",
            "roll_sendi": "Rol – Sendi",
            "kantilever_kiri": "Kantilever kiri",
            "kantilever_kanan": "Kantilever kanan"
        }[x])
        tumpuan = normalisasi_tumpuan(pilihan)

    st.subheader("Tambah beban")
    if "loads" not in st.session_state:
        st.session_state.loads = []

    with st.form("form_beban", clear_on_submit=True):
        jenis = st.selectbox("Jenis beban", [
            "titik", "miring", "merata", "merata_sebagian", "segitiga"
        ], format_func=lambda x: {
            "titik": "Beban titik",
            "miring": "Beban miring",
            "merata": "Beban merata sepanjang balok",
            "merata_sebagian": "Beban merata sebagian",
            "segitiga": "Beban segitiga (0 di kiri, maksimum di kanan)"
        }[x])
        a, b, c = st.columns(3)
        with a:
            nilai = st.number_input("Nilai / intensitas (kN atau kN/m)", value=10.0, step=1.0)
        with b:
            posisi = st.number_input("Posisi awal (m)", min_value=0.0, value=1.0, step=0.5)
        with c:
            sudut = st.number_input("Sudut beban miring (°)", value=45.0, step=5.0)
        d, e = st.columns(2)
        with d:
            q_akhir = st.number_input("Intensitas maksimum segitiga (kN/m)", min_value=0.0, value=10.0, step=1.0)
        with e:
            posisi_akhir = st.number_input("Posisi akhir beban sebagian (m)", min_value=0.0, value=4.0, step=0.5)
        tambah = st.form_submit_button("＋ Tambahkan beban", use_container_width=True)
        if tambah:
            st.session_state.loads.append([jenis, float(nilai), float(posisi),
                                            float(sudut), float(q_akhir),
                                            float(posisi_akhir)])

    if st.session_state.loads:
        st.markdown("**Daftar beban saat ini**")
        load_df = pd.DataFrame(st.session_state.loads, columns=[
            "jenis", "nilai", "posisi", "sudut", "q_akhir", "posisi_akhir"
        ])
        edited = st.data_editor(load_df, use_container_width=True, hide_index=True,
                                num_rows="dynamic", key="editor_beban")
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Terapkan perubahan tabel", use_container_width=True):
                st.session_state.loads = edited.fillna(0).values.tolist()
                st.rerun()
        with col_b:
            if st.button("Hapus semua beban", use_container_width=True):
                st.session_state.loads = []
                st.rerun()
        beban_rows = [
            [str(r[0]).strip().lower(), float(r[1]), float(r[2]),
             float(r[3]), float(r[4]), float(r[5])]
            for r in st.session_state.loads
        ]
    else:
        st.info("Belum ada beban. Tambahkan minimal satu beban untuk memulai analisis.")

if L is not None and pembagi is not None and tumpuan is not None:
    st.divider()
    st.subheader("Ringkasan model")
    st.write(f"**Panjang:** {L:g} m  ·  **Pembagi:** {pembagi}  ·  **Tumpuan:** {tumpuan}")
    if not beban_rows:
        st.warning("Belum ada data beban. Tambahkan beban atau unggah file input yang berisi beban.")
    else:
        try:
            if L <= 0 or int(pembagi) <= 0:
                raise ValueError("Panjang dan jumlah pembagi harus lebih dari nol.")
            for b in beban_rows:
                if b[0] not in ("titik", "miring", "merata", "merata_sebagian", "segitiga"):
                    raise ValueError(f"Jenis beban tidak dikenal: {b[0]}")
                if b[2] < 0 or b[2] > L:
                    raise ValueError(f"Posisi beban {b[2]} m berada di luar panjang balok.")
                if b[0] == "merata_sebagian" and (b[5] < 0 or b[5] > L):
                    raise ValueError("Posisi akhir beban sebagian harus berada di dalam balok.")
            if tumpuan not in ("sendi_roll", "roll_sendi", "kantilever_kiri", "kantilever_kanan"):
                raise ValueError(f"Jenis tumpuan tidak didukung: {tumpuan}")

            reaksi, x_N, N_list, x_D, D_list, x_M, M_list = hitung_hasil(
                float(L), int(pembagi), tumpuan, beban_rows
            )
            HA, VA, MA, HB, VB, MB = reaksi

            st.subheader("Reaksi tumpuan")
            metrics = st.columns(6)
            for col, label, value, unit in zip(
                metrics, ["HA", "VA", "MA", "HB", "VB", "MB"],
                reaksi, ["kN", "kN", "kNm", "kN", "kN", "kNm"]
            ):
                col.metric(label, f"{value:.3f} {unit}")

            st.subheader("Diagram gaya dalam")
            tabs = st.tabs(["Bidang Normal (N)", "Bidang Lintang (D)", "Bidang Momen (M)"])
            plot_specs = [
                (tabs[0], x_N, N_list, "orange", "Bidang Gaya Normal", "Gaya Normal (kN)", False),
                (tabs[1], x_D, D_list, "green", "Bidang Gaya Lintang", "Gaya Lintang (kN)", False),
                (tabs[2], x_M, M_list, "blue", "Bidang Momen", "Momen (kNm)", True)
            ]
            for tab, xs, ys, color, title, ylabel, invert in plot_specs:
                with tab:
                    fig, ax = plt.subplots(figsize=(10, 4.5))
                    ax.plot(xs, ys, color=color, linewidth=2, label=title)
                    ax.fill_between(xs, ys, color=color, alpha=0.25)
                    ax.axhline(0, color="black", linewidth=0.8)
                    if invert:
                        ax.invert_yaxis()
                    ax.set_title(title)
                    ax.set_xlabel("Jarak x (m)")
                    ax.set_ylabel(ylabel)
                    ax.grid(True, alpha=0.3)
                    ax.legend()
                    st.pyplot(fig, use_container_width=True)
                    plt.close(fig)

            st.subheader("Tabel hasil")
            t1, t2, t3 = st.tabs(["Normal", "Lintang", "Momen"])
            with t1:
                st.dataframe(pd.DataFrame({"x (m)": x_N, "N (kN)": N_list}), use_container_width=True)
            with t2:
                st.dataframe(pd.DataFrame({"x (m)": x_D, "D (kN)": D_list}), use_container_width=True)
            with t3:
                st.dataframe(pd.DataFrame({"x (m)": x_M, "M (kNm)": M_list}), use_container_width=True)

            lines = [
                f"Tumpuan: {tumpuan}",
                f"HA = {HA:.3f} kN, VA = {VA:.3f} kN, MA = {MA:.3f} kNm, "
                f"HB = {HB:.3f} kN, VB = {VB:.3f} kN, MB = {MB:.3f} kNm",
                "",
                "Bidang Normal:",
                *[f"N {x} = {n:.3f} kN" for x, n in zip(x_N, N_list)],
                "",
                "Bidang Lintang:",
                *[f"D {x} = {d:.3f} kN" for x, d in zip(x_D, D_list)],
                "",
                "Bidang Momen:",
                *[f"M {x} = {m:.3f} kNm" for x, m in zip(x_M, M_list)]
            ]
            hasil_txt = "\n".join(lines)
            st.download_button("⬇️ Unduh hasil perhitungan (.txt)", hasil_txt,
                               file_name="hasil_analisis_balok.txt", mime="text/plain")

            image_buffers = []
            for xs, ys, color, title, ylabel, invert in [
                (x_N, N_list, "orange", "Bidang Gaya Normal", "Gaya Normal (kN)", False),
                (x_D, D_list, "green", "Bidang Gaya Lintang", "Gaya Lintang (kN)", False),
                (x_M, M_list, "blue", "Bidang Momen", "Momen (kNm)", True)
            ]:
                fig, ax = plt.subplots(figsize=(9, 4))
                ax.plot(xs, ys, color=color, linewidth=2)
                ax.fill_between(xs, ys, color=color, alpha=0.25)
                ax.axhline(0, color="black", linewidth=0.8)
                if invert:
                    ax.invert_yaxis()
                ax.set_title(title); ax.set_xlabel("Jarak x (m)")
                ax.set_ylabel(ylabel); ax.grid(True, alpha=0.3)
                buf = io.BytesIO()
                fig.savefig(buf, format="png", dpi=160, bbox_inches="tight")
                plt.close(fig)
                image_buffers.append(buf.getvalue())

            zip_buffer = io.BytesIO()
            import zipfile
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for name, data in zip(
                    ["grafik_normal.png", "grafik_lintang.png", "grafik_momen.png"],
                    image_buffers
                ):
                    zf.writestr(name, data)
            st.download_button("⬇️ Unduh ketiga grafik (.zip)", zip_buffer.getvalue(),
                               file_name="grafik_analisis_balok.zip",
                               mime="application/zip")

            st.caption("Catatan: dashboard mempertahankan rumus dari kode asli yang kamu kirim. Periksa kembali hasil dengan contoh hitungan pembanding sebelum digunakan untuk keputusan desain nyata.")

        except Exception as e:
            st.error(f"Analisis belum dapat dijalankan: {e}")
else:
    st.info("Masukkan data balok atau unggah file input untuk memulai.")
