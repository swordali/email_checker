# SWORD BROS. Email Checker

Excel, CSV veya TXT dosyasındaki mail adreslerini kontrol eden Streamlit uygulaması.

## Özellikler

- Email format kontrolü
- Domain çıkarma
- MX kaydı kontrolü
- Kişisel mail / iş maili ayrımı
- Disposable mail şüphesi
- Domain bazlı özet
- CSV ve Excel rapor indirme

## Önemli Not

Bu uygulama bir mail adresinin kesin aktif olduğunu garanti etmez. Format, domain ve MX kaydı üzerinden risk/temizlik raporu üretir. SMTP mailbox doğrulaması birçok büyük mail sağlayıcısında yanıltıcı sonuç verebilir.

## Lokal Çalıştırma

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Streamlit Community Cloud ile Yayınlama

1. GitHub'da yeni bir repository oluştur.
2. Bu dosyaları repository içine yükle:
   - `app.py`
   - `requirements.txt`
   - `README.md`
3. https://streamlit.io/cloud adresine gir.
4. GitHub hesabını bağla.
5. New app seç.
6. Repository seç.
7. Main file path olarak şunu yaz:

```text
app.py
```

8. Deploy butonuna bas.

## Dosya Formatı

Excel veya CSV içinde bir `email` kolonu olması önerilir. Kolon adı farklıysa uygulama içinde ilgili kolon seçilebilir.

Örnek:

| email |
|---|
| ali@example.com |
| info@swordbros.com |

## Çıktı Kolonları

- `email`
- `normalized_email`
- `domain`
- `format_valid`
- `mx_valid`
- `mx_records`
- `email_type`
- `status`
- `recommendation`
