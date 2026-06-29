import io
import re
import socket
from concurrent.futures import ThreadPoolExecutor, as_completed

import dns.resolver
import pandas as pd
import streamlit as st
from email_validator import validate_email, EmailNotValidError

st.set_page_config(
    page_title="SWORD BROS. Email Checker",
    page_icon="📧",
    layout="wide",
)

FREE_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "hotmail.com", "outlook.com", "live.com", "msn.com",
    "yahoo.com", "yahoo.co.uk", "yahoo.de", "icloud.com", "me.com", "mac.com",
    "mail.ru", "bk.ru", "inbox.ru", "list.ru", "yandex.ru", "yandex.com", "ya.ru",
    "rambler.ru", "proton.me", "protonmail.com", "aol.com", "gmx.com", "gmx.de",
    "web.de", "zoho.com", "pm.me", "tutanota.com"
}

DISPOSABLE_HINTS = {
    "10minutemail", "tempmail", "temp-mail", "guerrillamail", "mailinator", "yopmail",
    "trashmail", "getnada", "sharklasers", "dispostable", "fakeinbox"
}

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(raw_email: str) -> str:
    if pd.isna(raw_email):
        return ""
    return str(raw_email).strip().lower()


def validate_format(email: str):
    if not email or not EMAIL_REGEX.match(email):
        return False, ""
    try:
        result = validate_email(email, check_deliverability=False)
        return True, result.normalized.lower()
    except EmailNotValidError:
        return False, ""


def get_domain(email: str) -> str:
    try:
        return email.split("@", 1)[1].lower().strip()
    except Exception:
        return ""


def check_mx(domain: str, timeout: float = 4.0):
    resolver = dns.resolver.Resolver()
    resolver.timeout = timeout
    resolver.lifetime = timeout
    try:
        answers = resolver.resolve(domain, "MX")
        mx_records = sorted([(r.preference, str(r.exchange).rstrip(".")) for r in answers])
        mx_hosts = [host for _, host in mx_records]
        return True, ", ".join(mx_hosts), mx_hosts
    except dns.resolver.NXDOMAIN:
        return False, "", []
    except dns.resolver.NoAnswer:
        return False, "", []
    except dns.resolver.NoNameservers:
        return False, "", []
    except Exception:
        return False, "", []


def domain_type(domain: str) -> str:
    if domain in FREE_EMAIL_DOMAINS:
        return "FREE_EMAIL"
    if any(hint in domain for hint in DISPOSABLE_HINTS):
        return "DISPOSABLE_SUSPECT"
    return "BUSINESS_EMAIL"


def make_recommendation(status: str, email_type: str) -> str:
    if status == "INVALID_FORMAT":
        return "Sil / düzelt"
    if status in {"DOMAIN_NOT_FOUND_OR_NO_MX", "NO_MX"}:
        return "Pasif olabilir, kontrol et"
    if email_type == "DISPOSABLE_SUSPECT":
        return "Riskli / kullanma"
    if status == "MX_OK":
        return "Kullanılabilir olabilir"
    return "Manuel kontrol"


def check_email(email: str):
    original = normalize_email(email)
    is_valid_format, normalized = validate_format(original)

    if not is_valid_format:
        return {
            "email": original,
            "normalized_email": "",
            "domain": "",
            "format_valid": "NO",
            "mx_valid": "NO",
            "mx_records": "",
            "email_type": "",
            "status": "INVALID_FORMAT",
            "recommendation": "Sil / düzelt",
        }

    domain = get_domain(normalized)
    mx_valid, mx_records, _mx_hosts = check_mx(domain)
    e_type = domain_type(domain)

    if mx_valid:
        status = "MX_OK"
    else:
        status = "DOMAIN_NOT_FOUND_OR_NO_MX"

    return {
        "email": original,
        "normalized_email": normalized,
        "domain": domain,
        "format_valid": "YES",
        "mx_valid": "YES" if mx_valid else "NO",
        "mx_records": mx_records,
        "email_type": e_type,
        "status": status,
        "recommendation": make_recommendation(status, e_type),
    }


def read_uploaded_file(uploaded_file):
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        try:
            return pd.read_csv(uploaded_file)
        except UnicodeDecodeError:
            uploaded_file.seek(0)
            return pd.read_csv(uploaded_file, encoding="latin1")
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return pd.read_excel(uploaded_file)
    if name.endswith(".txt"):
        content = uploaded_file.read().decode("utf-8", errors="ignore")
        emails = [line.strip() for line in content.splitlines() if line.strip()]
        return pd.DataFrame({"email": emails})
    raise ValueError("Sadece CSV, Excel veya TXT dosyası desteklenir.")


def to_excel_bytes(df: pd.DataFrame, summary: pd.DataFrame):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Email Results")
        summary.to_excel(writer, index=False, sheet_name="Domain Summary")
    return output.getvalue()


st.title("📧 SWORD BROS. Email Checker")
st.caption("Excel / CSV / TXT içindeki mail adreslerini format, domain ve MX kaydı açısından kontrol eder.")

with st.expander("Önemli not", expanded=True):
    st.write(
        "Bu araç mail adresinin kesin aktif olduğunu garanti etmez. "
        "Format, domain ve MX kayıtlarını kontrol eder. SMTP mailbox kontrolü özellikle Gmail, Outlook, Yandex ve kurumsal sunucularda yanıltıcı olabilir. "
        "Bu nedenle sonuçlar risk/temizlik raporu olarak değerlendirilmelidir."
    )

uploaded_file = st.file_uploader("Mail listeni yükle", type=["xlsx", "xls", "csv", "txt"])

if uploaded_file:
    try:
        df = read_uploaded_file(uploaded_file)
    except Exception as e:
        st.error(f"Dosya okunamadı: {e}")
        st.stop()

    st.subheader("1. Dosya Önizleme")
    st.dataframe(df.head(20), use_container_width=True)

    columns = list(df.columns)
    default_index = 0
    for i, col in enumerate(columns):
        if str(col).lower().strip() in {"email", "e-mail", "mail", "email address", "mail address"}:
            default_index = i
            break

    email_column = st.selectbox("Email kolonu hangisi?", columns, index=default_index)

    col1, col2, col3 = st.columns(3)
    with col1:
        max_workers = st.slider("Paralel kontrol sayısı", 5, 50, 20)
    with col2:
        remove_duplicates = st.checkbox("Tekrarlanan mailleri temizle", value=True)
    with col3:
        only_non_empty = st.checkbox("Boş satırları atla", value=True)

    emails_series = df[email_column].astype(str)
    if only_non_empty:
        emails_series = emails_series[emails_series.str.strip() != ""]
    emails = emails_series.map(normalize_email)
    if remove_duplicates:
        emails = emails.drop_duplicates()

    st.info(f"Kontrol edilecek mail sayısı: {len(emails)}")

    if st.button("Kontrolü Başlat", type="primary"):
        results = []
        progress = st.progress(0)
        status_text = st.empty()

        email_list = emails.tolist()
        total = len(email_list)

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_email = {executor.submit(check_email, email): email for email in email_list}
            for i, future in enumerate(as_completed(future_to_email), start=1):
                try:
                    results.append(future.result())
                except Exception as e:
                    original_email = future_to_email[future]
                    results.append({
                        "email": original_email,
                        "normalized_email": "",
                        "domain": "",
                        "format_valid": "UNKNOWN",
                        "mx_valid": "UNKNOWN",
                        "mx_records": "",
                        "email_type": "",
                        "status": "CHECK_ERROR",
                        "recommendation": f"Hata: {e}",
                    })
                progress.progress(i / total)
                status_text.text(f"Kontrol ediliyor: {i}/{total}")

        result_df = pd.DataFrame(results)
        result_df = result_df.sort_values(["status", "domain", "email"], na_position="last")

        domain_summary = (
            result_df.groupby(["domain", "email_type", "mx_valid"], dropna=False)
            .size()
            .reset_index(name="count")
            .sort_values("count", ascending=False)
        )

        st.success("Kontrol tamamlandı.")

        st.subheader("2. Özet")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Toplam", len(result_df))
        c2.metric("MX OK", int((result_df["mx_valid"] == "YES").sum()))
        c3.metric("Format Hatalı", int((result_df["status"] == "INVALID_FORMAT").sum()))
        c4.metric("Business Email", int((result_df["email_type"] == "BUSINESS_EMAIL").sum()))

        st.subheader("3. Sonuçlar")
        st.dataframe(result_df, use_container_width=True)

        st.subheader("4. Domain Özeti")
        st.dataframe(domain_summary, use_container_width=True)

        csv_bytes = result_df.to_csv(index=False).encode("utf-8-sig")
        excel_bytes = to_excel_bytes(result_df, domain_summary)

        st.download_button(
            "CSV indir",
            data=csv_bytes,
            file_name="email_kontrol_sonuc.csv",
            mime="text/csv",
        )
        st.download_button(
            "Excel indir",
            data=excel_bytes,
            file_name="email_kontrol_sonuc.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
else:
    st.warning("Başlamak için Excel, CSV veya TXT dosyası yükle.")

st.divider()
st.caption("SWORD BROS. | Email List Cleaning Tool")
